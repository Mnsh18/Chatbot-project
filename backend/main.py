from fastapi.staticfiles import StaticFiles
from fastapi import (
    Request,
    FastAPI,
    Depends,
    HTTPException,
    status,
    Header,
    UploadFile,
    File
)
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from database import get_db

from schemas import (
    UserCreate,
    UserResponse,
    UserLogin,
    CompanyCreate,
    CompanyResponse,
    KnowledgeBaseCreate,
    KnowledgeBaseResponse,
    ChatRequest,
    WebsiteIntegrationCreate,
    WebsiteIntegrationUpdate,
    WebsiteIntegrationResponse
)

from security import (
    hash_password,
    verify_password,
    create_access_token,
    verify_access_token,
    create_widget_session_token,
    verify_widget_session_token
)

import models

from qdrant_db import qdrant_client

from rag.pdf_loader import extract_structured_pdf
from rag.chunking_v2 import split_structured_pdf_into_chunks
from rag.embeddings import generate_embeddings

from rag.vector_store import (
    create_collection,
    store_embeddings,
    search_similar_chunks,
    delete_document_embeddings,
    delete_knowledge_base_embeddings,
    inspect_knowledge_base_vectors,
    get_knowledge_base_chunks
)

from rag.generation import (
    generate_answer,
    generate_suggested_questions,
    generate_follow_up_questions
)

import os
import uuid
import time
import secrets

from pathlib import Path
from urllib.parse import urlsplit

app = FastAPI()


DEFAULT_ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:5500",
    "http://127.0.0.1:5500",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:3001",
    "http://127.0.0.1:3001"
]

allowed_origins = os.getenv("ALLOWED_ORIGINS")

if allowed_origins:
    allowed_origins = [
        origin.strip().rstrip("/")
        for origin in allowed_origins.split(",")
        if origin.strip()
    ]
else:
    allowed_origins = DEFAULT_ALLOWED_ORIGINS

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
LOGO_UPLOAD_DIR = UPLOAD_DIR / "logos"
LOGO_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app.mount(
    "/uploads/logos",
    StaticFiles(directory=str(LOGO_UPLOAD_DIR)),
    name="logos"
)

oauth2_scheme = HTTPBearer()

def verify_internal_request(
    x_internal_secret: str = Header(...)
):
    expected_secret = os.getenv("CHATBOT_INTERNAL_SECRET")

    if not expected_secret:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal authentication is not configured"
        )

    if not secrets.compare_digest(
        x_internal_secret,
        expected_secret
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized internal request"
        )

    return True

@app.get("/qdrant-health")
def qdrant_health():
    try:
        collections = qdrant_client.get_collections()

        return {
            "status": "connected",
            "collections": [
                collection.name
                for collection in collections.collections
            ]
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail="Qdrant connection failed"
        )


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    token = credentials.credentials

    user_id = verify_access_token(token)

    try:
        user_id = int(user_id)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )

    user = db.query(models.User).filter(
        models.User.id == user_id
    ).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )

    return user


@app.get("/")
def home():
    return {"message": "XT Academy RAG Chatbot API is running!"}


# REGISTRATION ENDPOINT
@app.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    user: UserCreate,
    db: Session = Depends(get_db)
):
    existing_user = db.query(models.User).filter(
        models.User.email == user.email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered"
        )

    hashed_password = hash_password(user.password)

    new_user = models.User(
        name=user.name,
        email=user.email,
        password_hash=hashed_password
    )

    db.add(new_user)

    try:
        db.commit()
        db.refresh(new_user)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered"
        )

    return new_user


# LOGIN ENDPOINT
@app.post("/login")
def login_user(
    user: UserLogin,
    db: Session = Depends(get_db)
):
    try:
        existing_user = db.query(models.User).filter(
            models.User.email == user.email
        ).first()

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error occurred"
        )

    if not existing_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    if not verify_password(
        user.password,
        existing_user.password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )

    access_token = create_access_token(
        data={"sub": str(existing_user.id)}
    )

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }


# PROFILE ENDPOINT
@app.get("/profile")
def get_profile(
    current_user: models.User = Depends(get_current_user)
):
    return {
        "id": current_user.id,
        "name": current_user.name,
        "email": current_user.email
    }


# CREATE COMPANY

@app.post(
    "/companies",
    response_model=CompanyResponse,
    status_code=status.HTTP_201_CREATED
)
def create_company(
    company: CompanyCreate,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    existing_company = db.query(models.Company).filter(
        models.Company.name == company.name
    ).first()

    if existing_company:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A company with this name already exists"
        )

    new_company = models.Company(
        name=company.name
    )

    db.add(new_company)

    try:
        db.commit()
        db.refresh(new_company)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to create company"
        )

    return new_company

# GET ALL COMPANIES

@app.get(
    "/companies",
    response_model=list[CompanyResponse]
)
def get_companies(
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    companies = db.query(models.Company).order_by(
        models.Company.id.asc()
    ).all()

    return companies

#DELETE COMPANY
@app.delete("/companies/{company_id}")
def delete_company(
    company_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    # Check whether the company exists
    company = db.query(models.Company).filter(
        models.Company.id == company_id
    ).first()

    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found"
        )

    # Check whether the company has any Knowledge Bases
    knowledge_bases = db.query(models.KnowledgeBase).filter(
        models.KnowledgeBase.company_id == company_id
    ).count()

    if knowledge_bases > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete company because it has associated Knowledge Bases"
        )

    # Delete the company
    db.delete(company)
    db.commit()

    return {
        "message": "Company deleted successfully",
        "company_id": company_id
    }

# CREATE KNOWLEDGE BASE

@app.post(
    "/knowledge-bases",
    status_code=status.HTTP_201_CREATED
)
def create_knowledge_base(
    kb: KnowledgeBaseCreate,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    existing_kb = db.query(models.KnowledgeBase).filter(
        models.KnowledgeBase.website_url == kb.website_url
    ).first()

    if existing_kb:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A knowledge base with this website URL already exists"
        )

    # Check whether the selected company exists
    existing_company = db.query(models.Company).filter(
        models.Company.id == kb.company_id
    ).first()

    if not existing_company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found"
        )

    # Create knowledge base under the selected company
    new_kb = models.KnowledgeBase(
        name=kb.name,
        website_url=kb.website_url,
        contact_phone=kb.contact_phone,
        contact_email=kb.contact_email,
        company_id=kb.company_id
    )

    db.add(new_kb)

    try:
        db.commit()
        db.refresh(new_kb)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A knowledge base with this website URL already exists"
        )

    return new_kb




# GET ALL KNOWLEDGE BASES OWNED BY THE LOGGED-IN USER


@app.get(
    "/knowledge-bases",
    response_model=list[KnowledgeBaseResponse]
)
def get_knowledge_bases(
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    knowledge_bases = db.query(models.KnowledgeBase).all()

    return knowledge_bases

#GET COMPANIES
@app.get(
    "/companies/{company_id}/knowledge-bases",
    response_model=list[KnowledgeBaseResponse]
)
def get_company_knowledge_bases(
    company_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    # Check whether the company exists
    company = db.query(models.Company).filter(
        models.Company.id == company_id
    ).first()

    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found"
        )

    # Fetch only knowledge bases belonging to this company
    knowledge_bases = db.query(models.KnowledgeBase).filter(
        models.KnowledgeBase.company_id == company_id
    ).all()

    return knowledge_bases


# GET ALL DOCUMENTS INSIDE A SPECIFIC KNOWLEDGE BASE

@app.get("/knowledge-bases/{knowledge_base_id}/documents")
def get_knowledge_base_documents(
    knowledge_base_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    knowledge_base = db.query(models.KnowledgeBase).filter(
        models.KnowledgeBase.id == knowledge_base_id
    ).first()

    if not knowledge_base:
        raise HTTPException(
            status_code=404,
            detail="Knowledge base not found"
        )

    documents = db.query(models.Document).filter(
        models.Document.knowledge_base_id == knowledge_base_id
    ).all()

    return [
        {
            "id": document.id,
            "filename": document.filename,
            "status": document.status,
            "knowledge_base_id": document.knowledge_base_id
        }
        for document in documents
    ]

# DELETE A DOCUMENT

@app.delete(
    "/knowledge-bases/{knowledge_base_id}/documents/{document_id}"
)
def delete_document(
    knowledge_base_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    knowledge_base = db.query(models.KnowledgeBase).filter(
        models.KnowledgeBase.id == knowledge_base_id
    ).first()

    if not knowledge_base:
        raise HTTPException(
            status_code=404,
            detail="Knowledge base not found"
        )

    document = db.query(models.Document).filter(
        models.Document.id == document_id,
        models.Document.knowledge_base_id == knowledge_base_id
    ).first()

    if not document:
        raise HTTPException(
            status_code=404,
            detail="Document not found"
        )

    try:
        # Delete document vectors from Qdrant
        delete_document_embeddings(
            knowledge_base_id,
            document_id
        )

        # Delete the physical PDF file
        file_path = Path(document.file_path)

        if file_path.exists():
            file_path.unlink()

        # Delete the MySQL document record
        db.delete(document)
        db.commit()

        return {
            "message": "Document deleted successfully"
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to delete document"
        )


# DELETE A KNOWLEDGE BASE

@app.delete("/knowledge-bases/{knowledge_base_id}")
def delete_knowledge_base(
    knowledge_base_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    knowledge_base = db.query(models.KnowledgeBase).filter(
        models.KnowledgeBase.id == knowledge_base_id
    ).first()

    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge base not found"
        )

    # Collect uploaded PDF file paths before deleting database records
    documents = db.query(models.Document).filter(
        models.Document.knowledge_base_id == knowledge_base_id
    ).all()

    file_paths = [
        Path(document.file_path)
        for document in documents
        if document.file_path
    ]

    try:
        # Delete associated Qdrant vectors
        delete_knowledge_base_embeddings(knowledge_base_id)

        # Delete the knowledge base and associated database records
        db.delete(knowledge_base)
        db.commit()

    except Exception as e:
        db.rollback()
        print("DELETE KNOWLEDGE BASE ERROR:", repr(e))

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete knowledge base"
        )

    # Delete uploaded PDF files after successful database deletion
    cleanup_failed = False

    for file_path in file_paths:
        try:
            if file_path.exists():
                file_path.unlink()
        except OSError as e:
            cleanup_failed = True
            print("PDF CLEANUP ERROR:", repr(e))

    return {
        "message": "Knowledge base deleted successfully",
        "file_cleanup_warning": cleanup_failed
    }


#WEBSITE INTEGRATION ENDPOINT



@app.post(
    "/knowledge-bases/{knowledge_base_id}/integrations",
    response_model=WebsiteIntegrationResponse,
    status_code=status.HTTP_201_CREATED
)
def create_website_integration(
    knowledge_base_id: int,
    integration: WebsiteIntegrationCreate,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    # 1. Verify that the knowledge base exists
    knowledge_base = db.query(models.KnowledgeBase).filter(
        models.KnowledgeBase.id == knowledge_base_id
    ).first()

    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge base not found"
        )

    # 2. Validate the website domain
    parsed_domain = urlsplit(str(integration.allowed_domain))

    if (
        parsed_domain.path not in ("", "/")
        or parsed_domain.query
        or parsed_domain.fragment
        or parsed_domain.username
        or parsed_domain.password
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Please provide only the website origin, e.g. https://xtacademy.com"
        )

    allowed_domain = (
        f"{parsed_domain.scheme.lower()}://{parsed_domain.netloc.lower()}"
    )

    # 3. Check whether this domain is already registered
    existing_integration = db.query(
        models.WebsiteIntegration
    ).filter(
        models.WebsiteIntegration.allowed_domain == allowed_domain
    ).first()

    if existing_integration:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This domain is already registered"
        )

    # 4. Generate a unique public widget ID
    public_widget_id = secrets.token_urlsafe(32)

    # 5. Create the website integration with branding settings
    new_integration = models.WebsiteIntegration(
        knowledge_base_id=knowledge_base.id,
        public_widget_id=public_widget_id,
        allowed_domain=allowed_domain,
        display_name=integration.display_name,
        logo_url=str(integration.logo_url) if integration.logo_url else None,
        primary_color=integration.primary_color,
        welcome_message=integration.welcome_message,
        suggested_questions=integration.suggested_questions,
        is_active=True
    )

    # 6. Save the integration
    db.add(new_integration)

    try:
        db.commit()
        db.refresh(new_integration)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An integration with this domain or widget ID already exists"
        )

    # 7. Automatically generate suggested questions
    # for the newly created integration
    try:
        chunks = get_knowledge_base_chunks(knowledge_base_id)

        if chunks:
            questions = generate_suggested_questions(chunks)

            new_integration.suggested_questions = questions

            db.commit()
            db.refresh(new_integration)

            print(
                f"Generated suggested questions for integration "
                f"{new_integration.id}."
            )

        else:
            print(
                f"No document content found for knowledge base "
                f"{knowledge_base_id}. Suggested questions were not generated."
            )

    except Exception as e:
        db.rollback()
        print(
            "SUGGESTED QUESTIONS GENERATION ERROR:",
            repr(e)
        )

    return new_integration


# GET ALL INTEGRATIONS BELONGING TO A KNOWLEDGE BASE

@app.get(
    "/knowledge-bases/{knowledge_base_id}/integrations",
    response_model=list[WebsiteIntegrationResponse]
)
def get_website_integrations(
    knowledge_base_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    # Verify that the knowledge base exists
    knowledge_base = db.query(models.KnowledgeBase).filter(
        models.KnowledgeBase.id == knowledge_base_id
    ).first()

    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge base not found"
        )

    # Retrieve integrations connected to this knowledge base
    integrations = db.query(
        models.WebsiteIntegration
    ).filter(
        models.WebsiteIntegration.knowledge_base_id == knowledge_base_id
    ).all()

    return integrations


# ENABLE OR DISABLE A WEBSITE INTEGRATION

@app.patch(
    "/integrations/{integration_id}",
    response_model=WebsiteIntegrationResponse
)
def update_website_integration(
    integration_id: int,
    update_data: WebsiteIntegrationUpdate,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    # Find the integration
    integration = db.query(
        models.WebsiteIntegration
    ).filter(
        models.WebsiteIntegration.id == integration_id
    ).first()

    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration not found"
        )

    # Update the integration status
    update_fields = update_data.model_dump(exclude_unset=True)

    for field, value in update_fields.items():
        setattr(integration, field, value)

    try:
        db.commit()
        db.refresh(integration)

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update integration"
        )

    return integration


# UPLOAD WEBSITE INTEGRATION LOGO
@app.post("/integrations/{integration_id}/logo")
async def upload_integration_logo(
    integration_id: int,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    # Find the website integration
    integration = db.query(
        models.WebsiteIntegration
    ).filter(
        models.WebsiteIntegration.id == integration_id
    ).first()

    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration not found"
        )

    # Allowed image formats
    allowed_types = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp"
    }

    extension = Path(file.filename or "").suffix.lower()

    if extension not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PNG, JPG, JPEG and WebP images are allowed"
        )

    if file.content_type != allowed_types[extension]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image content type"
        )

    # Read image and enforce a 5 MB limit
    image_data = await file.read(5 * 1024 * 1024 + 1)

    if len(image_data) > 5 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Image size must not exceed 5 MB"
        )

    # Verify basic image file signatures
    valid_image = (
        (extension == ".png" and image_data.startswith(b"\x89PNG\r\n\x1a\n"))
        or (extension in [".jpg", ".jpeg"] and image_data.startswith(b"\xff\xd8\xff"))
        or (extension == ".webp" and image_data.startswith(b"RIFF") and image_data[8:12] == b"WEBP")
    )

    if not valid_image:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is not a valid image"
        )

    # Generate a unique filename
    unique_filename = f"{uuid.uuid4()}{extension}"
    file_path = LOGO_UPLOAD_DIR / unique_filename

    # Save image
    try:
        file_path.write_bytes(image_data)

        # Generate public image URL
        logo_url = (
            f"{str(request.base_url).rstrip('/')}"
            f"/uploads/logos/{unique_filename}"
        )

        # Update the integration
        integration.logo_url = logo_url

        db.commit()
        db.refresh(integration)

    except Exception:
        db.rollback()

        if file_path.exists():
            file_path.unlink()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to upload logo"
        )

    return {
        "message": "Logo uploaded successfully",
        "logo_url": logo_url
    }


# GENERATE SUGGESTED QUESTIONS FOR A WEBSITE INTEGRATION

@app.post(
    "/integrations/{integration_id}/generate-suggested-questions",
    response_model=WebsiteIntegrationResponse
)
def generate_integration_suggested_questions(
    integration_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    # 1. Find the website integration
    integration = db.query(
        models.WebsiteIntegration
    ).filter(
        models.WebsiteIntegration.id == integration_id
    ).first()

    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration not found"
        )

    # 2. Retrieve content from the associated knowledge base
    chunks = get_knowledge_base_chunks(
        integration.knowledge_base_id
    )

    if not chunks:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No document content found in this knowledge base."
        )

    # 3. Generate exactly 3 questions using Gemini
    try:
        questions = generate_suggested_questions(chunks)

    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(error)
        )

    # 4. Save the generated questions
    integration.suggested_questions = questions

    try:
        db.commit()
        db.refresh(integration)

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save suggested questions."
        )

    return integration

# DELETE A WEBSITE INTEGRATION

@app.delete("/integrations/{integration_id}")
def delete_website_integration(
    integration_id: int,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    # Find the integration
    integration = db.query(
        models.WebsiteIntegration
    ).filter(
        models.WebsiteIntegration.id == integration_id
    ).first()

    if integration is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Integration not found"
        )

    try:
        db.delete(integration)
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete integration"
        )

    return {
        "message": "Website integration deleted successfully"
    }

# UPLOAD DOCUMENT


@app.post(
    "/knowledge-bases/{knowledge_base_id}/documents",
    status_code=status.HTTP_201_CREATED
)
async def upload_document(
    knowledge_base_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    # Check whether the knowledge base exists
    knowledge_base = db.query(models.KnowledgeBase).filter(
        models.KnowledgeBase.id == knowledge_base_id
    ).first()

    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge base not found"
        )

    # Validate PDF file type
    if file.content_type != "application/pdf":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are allowed"
        )

    # Generate unique filename
    file_extension = Path(file.filename).suffix.lower()
    unique_filename = f"{uuid.uuid4()}{file_extension}"
    file_path = UPLOAD_DIR / unique_filename

    # Save uploaded PDF
    with open(file_path, "wb") as buffer:
        buffer.write(await file.read())

    print("UPLOAD ENDPOINT REACHED")

    # Extract structured PDF content
    pages = extract_structured_pdf(str(file_path))
    print("PDF PAGES EXTRACTED:", len(pages))

    # Split structured content into chunks
    chunks = split_structured_pdf_into_chunks(pages)
    print("TOTAL CHUNKS:", len(chunks))

    # Generate embeddings
    embeddings = generate_embeddings(chunks)
    print("EMBEDDING SHAPE:", embeddings.shape)

    # Create document record
    new_document = models.Document(
        filename=file.filename,
        file_path=str(file_path),
        status="pending",
        knowledge_base_id=knowledge_base_id
    )

    try:
        db.add(new_document)
        db.commit()
        db.refresh(new_document)

    except Exception as e:
        db.rollback()
        print("UPLOAD ERROR:", repr(e))

        if file_path.exists():
            file_path.unlink()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to save document"
        )

    # Store embeddings in Qdrant
    try:
        create_collection()

        store_embeddings(
            embeddings=embeddings,
            chunks=chunks,
            knowledge_base_id=knowledge_base_id,
            document_id=new_document.id
        )

    except Exception as e:
        import traceback

        print("QDRANT STORAGE ERROR:", repr(e))
        traceback.print_exc()

        new_document.status = "failed"
        db.commit()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to store document embeddings"
        )

    # Mark document as successfully uploaded
    new_document.status = "completed"
    db.commit()
    db.refresh(new_document)

    # Automatically generate suggested questions for connected integrations
    try:
        integrations = db.query(
            models.WebsiteIntegration
        ).filter(
            models.WebsiteIntegration.knowledge_base_id == knowledge_base_id,
            models.WebsiteIntegration.is_active == True
        ).all()

        if integrations:
            # Retrieve all chunks belonging to this knowledge base
            all_chunks = get_knowledge_base_chunks(knowledge_base_id)

            if all_chunks:
                # Generate exactly 3 questions
                questions = generate_suggested_questions(all_chunks)

                # Save questions to all connected active integrations
                for integration in integrations:
                    integration.suggested_questions = questions

                db.commit()

                print(
                    f"Generated suggested questions for {len(integrations)} integration(s)."
                )

    except Exception as e:
        db.rollback()
        print("SUGGESTED QUESTIONS GENERATION ERROR:", repr(e))

    return new_document



# CHAT WITH KNOWLEDGE BASE


@app.post("/knowledge-bases/{knowledge_base_id}/chat")
async def chat_with_knowledge_base(
    knowledge_base_id: int,
    request: ChatRequest,
    db: Session = Depends(get_db),
    _: bool = Depends(verify_internal_request)
):
    total_start = time.perf_counter()

    # Verify that the knowledge base exists
    knowledge_base = db.query(models.KnowledgeBase).filter(
        models.KnowledgeBase.id == knowledge_base_id
    ).first()

    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge base not found"
        )

    # Generate question embedding
    embedding_start = time.perf_counter()

    question_embedding = generate_embeddings([request.question])[0]

    embedding_time = time.perf_counter() - embedding_start
    print(f"Question embedding time: {embedding_time:.4f} seconds")

    # Retrieve similar chunks from Qdrant
    retrieval_start = time.perf_counter()

    retrieved_chunks = search_similar_chunks(
        query_embedding=question_embedding,
        knowledge_base_id=knowledge_base_id,
        limit=10
    )

    print("\n===== RETRIEVED CHUNKS =====")

    for i, chunk in enumerate(retrieved_chunks):
        print(f"\nChunk {i + 1}")
        print("Score:", chunk.score)
        print("Text:", chunk.payload["text"])
        print("============================\n")

    retrieval_time = time.perf_counter() - retrieval_start
    print(f"Qdrant retrieval time: {retrieval_time:.4f} seconds")

    # Handle cases where no relevant chunks are retrieved
    if not retrieved_chunks:
        total_time = time.perf_counter() - total_start
        print(f"Total request time: {total_time:.4f} seconds")

        answer = (
            "I don't have enough information to answer that question."
        )

        contact_details = []

        if knowledge_base.contact_phone:
            contact_details.append(
                f"- Phone: {knowledge_base.contact_phone}"
            )

        if knowledge_base.contact_email:
            contact_details.append(
                f"- Email: {knowledge_base.contact_email}"
            )

        if contact_details:
            answer += (
                "\n\nFor accurate information, please contact "
                "the organization:\n\n"
                + "\n".join(contact_details)
            )

        return {"answer": answer}

    # Generate answer using Gemini
    gemini_start = time.perf_counter()

    answer = generate_answer(
        question=request.question,
        retrieved_chunks=retrieved_chunks,
        contact_phone=knowledge_base.contact_phone,
        contact_email=knowledge_base.contact_email
    )

    gemini_time = time.perf_counter() - gemini_start
    print(f"Gemini generation time: {gemini_time:.4f} seconds")

    # Calculate total time
    total_time = time.perf_counter() - total_start
    print(f"Total request time: {total_time:.4f} seconds")

    return {"answer": answer}




@app.post("/widget/session/{public_widget_id}")
def create_widget_session(
    public_widget_id: str,
    request: Request,
    db: Session = Depends(get_db)
):
    origin = request.headers.get("origin")

    if not origin:
        raise HTTPException(
            status_code=403,
            detail="Website origin is required"
        )

    parsed_origin = urlsplit(origin)

    if (
        not parsed_origin.scheme
        or not parsed_origin.netloc
        or parsed_origin.path
        or parsed_origin.query
        or parsed_origin.fragment
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid website origin"
        )

    requested_origin = (
        f"{parsed_origin.scheme.lower()}://"
        f"{parsed_origin.netloc.lower()}"
    )

    # 1. Find the website integration
    integration = db.query(
        models.WebsiteIntegration
    ).filter(
        models.WebsiteIntegration.public_widget_id == public_widget_id
    ).first()

    if integration is None:
        raise HTTPException(
            status_code=404,
            detail="Invalid widget ID"
        )

    # 2. Check whether integration is active
    if not integration.is_active:
        raise HTTPException(
            status_code=403,
            detail="This website integration is disabled"
        )

    # 3. Verify the requesting website domain
    if requested_origin != integration.allowed_domain:
        raise HTTPException(
            status_code=403,
            detail="Website domain not authorized"
        )

    # 4. Generate session token
    token = create_widget_session_token(
        integration_id=integration.id,
        knowledge_base_id=integration.knowledge_base_id
    )

    # 5. Return session token and website branding
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": 600,
        "suggested_questions": integration.suggested_questions or [],
        "branding": {
            "display_name": integration.display_name,
            "logo_url": integration.logo_url,
            "primary_color": integration.primary_color,
            "welcome_message": integration.welcome_message
        }
    }



# PUBLIC WIDGET CHAT ENDPOINT



@app.post("/widget/chat")
async def widget_chat(
    request: ChatRequest,
    credentials: HTTPAuthorizationCredentials = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    # 1. Verify the widget session token
    token = credentials.credentials

    token_data = verify_widget_session_token(token)

    integration_id = token_data["integration_id"]
    knowledge_base_id = token_data["knowledge_base_id"]

    # 2. Verify that the integration still exists and is active
    integration = db.query(models.WebsiteIntegration).filter(
        models.WebsiteIntegration.id == integration_id,
        models.WebsiteIntegration.knowledge_base_id == knowledge_base_id,
        models.WebsiteIntegration.is_active == True
    ).first()

    if integration is None:
        raise HTTPException(
            status_code=403,
            detail="Widget integration is disabled or invalid"
        )

    # 3. Fetch the associated knowledge base
    knowledge_base = db.query(models.KnowledgeBase).filter(
        models.KnowledgeBase.id == knowledge_base_id
    ).first()

    if knowledge_base is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Knowledge base not found"
        )

    # 4. Validate the user's latest message
    import re

    cleaned_question = request.question.strip()

    if not re.search(r"[a-zA-Z0-9]", cleaned_question):
        return {
            "answer": (
                "I couldn't understand that message. "
                "Could you please ask a meaningful question?"
            ),
            "suggested_questions": []
        }

    # 5. Build a retrieval query using recent conversation context
    previous_user_questions = [
        msg.text
        for msg in request.history
        if msg.role == "user"
    ][-3:]

    retrieval_query = "\n".join(
        previous_user_questions + [cleaned_question]
    )

    # Generate embedding using the contextual retrieval query
    question_embedding = generate_embeddings(
        [retrieval_query]
    )[0]

    # 6. Retrieve relevant chunks from Qdrant
    retrieved_chunks = search_similar_chunks(
        query_embedding=question_embedding,
        knowledge_base_id=knowledge_base_id,
        limit=25
    )

    print("\n--- QUESTION ---")
    print(cleaned_question)

    print("\n--- RETRIEVAL QUERY ---")
    print(retrieval_query)

    print("\n--- RETRIEVED CHUNKS ---")

    for chunk in retrieved_chunks:
        print("Chunk index:", chunk.payload.get("chunk_index"))
        print("Score:", chunk.score)
        print("Text:", chunk.payload["text"])
        print("-----------------------")

    # 7. Handle cases where no relevant chunks are retrieved
    if not retrieved_chunks:
        answer = (
            "I don't have enough information to answer that question."
        )

        contact_details = []

        if knowledge_base.contact_phone:
            contact_details.append(
                f"- Phone: {knowledge_base.contact_phone}"
            )

        if knowledge_base.contact_email:
            contact_details.append(
                f"- Email: {knowledge_base.contact_email}"
            )

        if contact_details:
            answer += (
                "\n\nFor accurate information, please contact "
                "the organization:\n\n"
                + "\n".join(contact_details)
            )

        return {
            "answer": answer,
            "suggested_questions": []
        }

    # 8. Generate answer using Gemini
    answer = generate_answer(
        question=cleaned_question,
        retrieved_chunks=retrieved_chunks,
        history=request.history,
        contact_phone=knowledge_base.contact_phone,
        contact_email=knowledge_base.contact_email
    )

    # 9. Generate context-aware follow-up suggestions
    suggested_questions = generate_follow_up_questions(
        question=cleaned_question,
        answer=answer,
        retrieved_chunks=retrieved_chunks,
        history=request.history
    )

    # 10. Return the answer and latest suggestions
    return {
        "answer": answer,
        "suggested_questions": suggested_questions
    }




@app.get("/debug/knowledge-base/{knowledge_base_id}/vectors")
def inspect_vectors(
    knowledge_base_id: int,
    _: bool = Depends(verify_internal_request)
):
    return inspect_knowledge_base_vectors(knowledge_base_id)


@app.get("/debug/knowledge-base/{knowledge_base_id}/chunks")
def inspect_chunks(
    knowledge_base_id: int,
    _: bool = Depends(verify_internal_request)
):
    results, _ = qdrant_client.scroll(
        collection_name="knowledge_chunks",
        scroll_filter={
            "must": [
                {
                    "key": "knowledge_base_id",
                    "match": {"value": knowledge_base_id}
                }
            ]
        },
        limit=100,
        with_payload=True,
        with_vectors=False
    )

    return [
        {
            "chunk_index": point.payload.get("chunk_index"),
            "document_id": point.payload.get("document_id"),
            "text": point.payload.get("text")
        }
        for point in results
    ]






if __name__ == "__main__":

    for pdf_path in Path("uploads").glob("*.pdf"):

        print(f"\n\n========== {pdf_path.name} ==========")

        pages = extract_structured_pdf(str(pdf_path))

        print("Total pages:", len(pages))

        for page in pages[2:3]:
            print(f"\nPage: {page['page_number']}")

            for block in page["blocks"]:
                print("Text:", block["text"])
                print("Font size:", block["max_font_size"])
                print("Spans:", block["spans"])
                print("-------------------")