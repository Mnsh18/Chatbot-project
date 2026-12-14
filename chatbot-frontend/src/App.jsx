
import { useState, useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import "./App.css";

const API_BASE_URL =
    import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

const DEFAULT_BRANDING = {
    display_name: "Assistant",
    logo_url: null,
    primary_color: "#D94350",
    welcome_message: "Hello! 👋 How can I help you today?"
};

// Convert both old string suggestions and new object suggestions
// into a consistent format.
function normalizeSuggestions(suggestions) {
    if (!Array.isArray(suggestions)) {
        return [];
    }

    return suggestions
        .filter((item) => {
            if (typeof item === "string") {
                return item.trim();
            }

            return (
                item &&
                typeof item.label === "string" &&
                item.label.trim() &&
                typeof item.question === "string" &&
                item.question.trim()
            );
        })
        .map((item) => {
            if (typeof item === "string") {
                return {
                    label: item.trim(),
                    question: item.trim()
                };
            }

            return {
                label: item.label.trim(),
                question: item.question.trim()
            };
        })
        .slice(0, 4);
}

function getCurrentTime() {
    return new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit"
    });
}

function getBrandInitials(name) {
    if (!name) return "AI";

    const words = name.trim().split(/\s+/);

    if (words.length >= 2) {
        return (words[0][0] + words[1][0]).toUpperCase();
    }

    return name.substring(0, 2).toUpperCase();
}

function App() {
    const [message, setMessage] = useState("");
    const [sessionToken, setSessionToken] = useState(null);
    const [loading, setLoading] = useState(false);

    const [branding, setBranding] = useState(DEFAULT_BRANDING);
    const [logoFailed, setLogoFailed] = useState(false);

    const [suggestedQuestions, setSuggestedQuestions] = useState([]);

    const [messages, setMessages] = useState([
        {
            role: "bot",
            text: DEFAULT_BRANDING.welcome_message,
            time: getCurrentTime()
        }
    ]);

    const messagesEndRef = useRef(null);
    const inputRef = useRef(null);

    // Receive widget session token, branding, and suggested questions
    // from the parent website.
    useEffect(() => {
        const handleMessage = (event) => {
            const params = new URLSearchParams(window.location.search);
            const expectedParentOrigin = params.get("parentOrigin");

            if (event.source !== window.parent) return;
            if (event.origin !== expectedParentOrigin) return;

            if (event.data?.type === "WIDGET_SESSION") {
                if (typeof event.data.token !== "string") return;

                const receivedBranding = event.data.branding || {};

                const displayName =
                    typeof receivedBranding.display_name === "string" &&
                    receivedBranding.display_name.trim()
                        ? receivedBranding.display_name.trim()
                        : DEFAULT_BRANDING.display_name;

                const logoUrl =
                    typeof receivedBranding.logo_url === "string" &&
                    receivedBranding.logo_url.trim()
                        ? receivedBranding.logo_url.trim()
                        : null;

                const primaryColor =
                    typeof receivedBranding.primary_color === "string" &&
                    /^#[0-9A-Fa-f]{6}$/.test(receivedBranding.primary_color)
                        ? receivedBranding.primary_color
                        : DEFAULT_BRANDING.primary_color;

                const welcomeMessage =
                    typeof receivedBranding.welcome_message === "string" &&
                    receivedBranding.welcome_message.trim()
                        ? receivedBranding.welcome_message.trim()
                        : DEFAULT_BRANDING.welcome_message;

                const updatedBranding = {
                    display_name: displayName,
                    logo_url: logoUrl,
                    primary_color: primaryColor,
                    welcome_message: welcomeMessage
                };

                setBranding(updatedBranding);
                setLogoFailed(false);
                setSessionToken(event.data.token);

                // Normalize initial suggestions.
                const receivedQuestions = normalizeSuggestions(
                    event.data.suggestedQuestions
                );

                setSuggestedQuestions(receivedQuestions);

                setMessages((previous) => {
                    if (
                        previous.length === 1 &&
                        previous[0].role === "bot"
                    ) {
                        return [
                            {
                                ...previous[0],
                                text: welcomeMessage
                            }
                        ];
                    }

                    return previous;
                });
            }
        };

        window.addEventListener("message", handleMessage);

        return () => {
            window.removeEventListener("message", handleMessage);
        };
    }, []);

    // Scroll to the latest message and suggestions.
    useEffect(() => {
        messagesEndRef.current?.scrollIntoView({
            behavior: "smooth",
            block: "end"
        });
    }, [messages, loading, suggestedQuestions]);

    // Send a message to the backend.
    const sendMessage = async (questionText = message) => {
        if (!questionText.trim() || loading) return;

        if (!sessionToken) {
            alert("Chatbot session is not ready. Please try again.");
            return;
        }

        const question = questionText.trim();

        const conversationHistory = messages
            .slice(-10)
            .map((msg) => ({
                role: msg.role === "bot" ? "assistant" : "user",
                text: msg.text
            }));

        const newMessage = {
            role: "user",
            text: question,
            time: getCurrentTime()
        };

        setMessages((previous) => [
            ...previous,
            newMessage
        ]);

        // Remove old suggestions while waiting for the response.
        setSuggestedQuestions([]);

        setMessage("");
        setLoading(true);

        try {
            const response = await fetch(`${API_BASE_URL}/widget/chat`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${sessionToken}`
                },
                body: JSON.stringify({
                    question: question,
                    history: conversationHistory
                })
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.detail || "Something went wrong.");
            }

            setMessages((previous) => [
                ...previous,
                {
                    role: "bot",
                    text: data.answer,
                    time: getCurrentTime()
                }
            ]);

            // Normalize the latest contextual suggestions.
            const newSuggestions = normalizeSuggestions(
                data.suggested_questions
            );

            setSuggestedQuestions(newSuggestions);

        } catch (error) {
            console.error("Chatbot API error:", error);

            setMessages((previous) => [
                ...previous,
                {
                    role: "bot",
                    text: "Sorry, something went wrong. Please try again.",
                    time: getCurrentTime()
                }
            ]);

            setSuggestedQuestions([]);

        } finally {
            setLoading(false);
            inputRef.current?.focus();
        }
    };

    const brandInitials = getBrandInitials(branding.display_name);

    // Render the configured logo or fall back to brand initials.
    const renderBrandLogo = (className) => (
        <div className={className} aria-hidden="true">
            {branding.logo_url && !logoFailed ? (
                <img
                    src={branding.logo_url}
                    alt=""
                    onError={() => setLogoFailed(true)}
                    style={{
                        width: "100%",
                        height: "100%",
                        objectFit: "contain",
                        borderRadius: "inherit"
                    }}
                />
            ) : (
                brandInitials
            )}
        </div>
    );

    return (
        <div
            className="chat-container"
            style={{
                "--primary-color": branding.primary_color
            }}
        >
            <header className="chat-header">
                <div className="header-brand">
                    {renderBrandLogo("brand-logo")}

                    <div className="header-info">
                        <h2>{branding.display_name}</h2>
                    </div>
                </div>

                <div className="header-assistant-label">
                    <span className="header-assistant-icon">✦</span>
                    AI Assistant
                </div>
            </header>

            <main className="chat-messages">
                <div className="conversation-date">
                    <span>Today</span>
                </div>

                {messages.map((msg, index) => (
                    <div
                        key={index}
                        className={`message-row ${msg.role}`}
                    >
                        {msg.role === "bot" && (
                            renderBrandLogo("bot-avatar")
                        )}

                        <div className={`message ${msg.role}`}>
                            <div className="message-text">
                                {msg.role === "bot" ? (
                                    <ReactMarkdown
                                        components={{
                                            a: ({ href, children }) => {
                                                const isExternal =
                                                    href?.startsWith("https://") ||
                                                    href?.startsWith("http://");

                                                return (
                                                    <a
                                                        href={href}
                                                        target={
                                                            isExternal
                                                                ? "_blank"
                                                                : undefined
                                                        }
                                                        rel={
                                                            isExternal
                                                                ? "noopener noreferrer"
                                                                : undefined
                                                        }
                                                    >
                                                        {children}
                                                    </a>
                                                );
                                            }
                                        }}
                                    >
                                        {msg.text}
                                    </ReactMarkdown>
                                ) : (
                                    msg.text
                                )}
                            </div>

                            <small className="message-time">
                                {msg.time}
                            </small>
                        </div>
                    </div>
                ))}

                {loading && (
                    <div className="message-row bot">
                        {renderBrandLogo("bot-avatar")}

                        <div className="message bot typing-message">
                            <div className="typing-label">Thinking</div>
                            <div className="typing-indicator">
                                <span></span>
                                <span></span>
                                <span></span>
                            </div>
                        </div>
                    </div>
                )}

                {/* Suggestions are now part of the scrollable conversation. */}
                {suggestedQuestions.length > 0 && (
                    <div className="suggestions-container">
                        <div className="suggestions-heading">
                            <span className="suggestions-sparkle">✦</span>
                            <p className="suggestions-title">
                                You could ask
                            </p>
                        </div>

                        <div className="suggestions-list">
                            {suggestedQuestions.map((suggestion, index) => (
                                <button
                                    key={index}
                                    type="button"
                                    className="suggestion-button"
                                    onClick={() =>
                                        sendMessage(suggestion.question)
                                    }
                                    disabled={!sessionToken || loading}
                                >
                                    <span className="suggestion-question">
                                        {suggestion.label}
                                    </span>

                                    <span
                                        className="suggestion-arrow"
                                        aria-hidden="true"
                                    >
                                        ↗
                                    </span>
                                </button>
                            ))}
                        </div>
                    </div>
                )}

                <div ref={messagesEndRef} />
            </main>

            <footer className="chat-footer">
                <form
                    className="chat-input"
                    onSubmit={(event) => {
                        event.preventDefault();
                        sendMessage();
                    }}
                >
                    <input
                        ref={inputRef}
                        type="text"
                        placeholder="Write your message..."
                        value={message}
                        onChange={(event) => setMessage(event.target.value)}
                        disabled={loading}
                        aria-label="Type your message"
                    />

                    <button
                        type="submit"
                        disabled={loading || !message.trim()}
                        aria-label="Send message"
                    >
                        <svg
                            viewBox="0 0 24 24"
                            width="20"
                            height="20"
                            fill="none"
                            stroke="currentColor"
                            strokeWidth="2"
                            strokeLinecap="round"
                            strokeLinejoin="round"
                            aria-hidden="true"
                        >
                            <path d="M22 2L11 13" />
                            <path d="M22 2L15 22L11 13L2 9L22 2Z" />
                        </svg>
                    </button>
                </form>

                <p className="footer-caption">
                    Powered by <strong>{branding.display_name}</strong>
                </p>
            </footer>
        </div>
    );
}

export default App;
