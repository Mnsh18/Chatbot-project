
(function () {
    // Configuration
    const API_BASE_URL = "https://xopuntech.duckdns.org";
    const CHATBOT_URL = "https://chatbot-project-ochre-one.vercel.app/";

    // Get widget ID from script tag
    const currentScript = document.currentScript;
    const PUBLIC_WIDGET_ID = currentScript?.dataset.widgetId;

    if (!PUBLIC_WIDGET_ID) {
        console.error(
            "Chatbot Widget Error: Missing data-widget-id attribute."
        );
        return;
    }

    let iframeLoaded = false;
    let sessionToken = null;
    let branding = null;
    let suggestedQuestions = [];
    // Launcher styles
    const launcherStyle = document.createElement("style");

    launcherStyle.textContent = `
        #chatbot-widget-button {
            position: fixed;
            bottom: 28px;
            right: 100px;
            width: 66px;
            height: 66px;
            border-radius: 50%;
            border: 3px solid white;
            background: linear-gradient(135deg, #ff5964, #e93648);
            color: white;
            cursor: pointer;
            z-index: 999999;
            display: flex;
            align-items: center;
            justify-content: center;
            box-shadow: 0 5px 20px rgba(233, 54, 72, 0.35);
            transition: transform 0.25s ease, box-shadow 0.25s ease;
            animation: chatbotPulse 2.5s infinite;
        }

        #chatbot-widget-button:hover {
            transform: scale(1.1);
            box-shadow: 0 8px 28px rgba(233, 54, 72, 0.5);
        }

        #chatbot-widget-button svg {
            width: 30px;
            height: 30px;
            fill: none;
            stroke: white;
            stroke-width: 2;
            stroke-linecap: round;
            stroke-linejoin: round;
        }

        #chatbot-launcher-label {
            position: fixed;
            bottom: 42px;
            right: 180px;
            background: white;
            color: #252525;
            padding: 11px 18px;
            border-radius: 20px;
            font-family: Arial, sans-serif;
            font-size: 14px;
            font-weight: 600;
            box-shadow: 0 3px 15px rgba(0, 0, 0, 0.12);
            z-index: 999998;
            white-space: nowrap;
        }

        #chatbot-launcher-label::after {
            content: "";
            position: absolute;
            width: 10px;
            height: 10px;
            background: white;
            border-radius: 50%;
            right: -9px;
            bottom: -5px;
        }

        #chatbot-launcher-label::before {
            content: "";
            position: absolute;
            width: 6px;
            height: 6px;
            background: white;
            border-radius: 50%;
            right: -15px;
            bottom: -12px;
        }

        @keyframes chatbotPulse {
            0%, 100% {
                box-shadow: 0 5px 20px rgba(233, 54, 72, 0.35);
            }

            50% {
                box-shadow:
                    0 5px 25px rgba(233, 54, 72, 0.65),
                    0 0 0 9px rgba(233, 54, 72, 0.08);
            }
        }

        @media (max-width: 480px) {
            #chatbot-widget-button {
                width: 58px;
                height: 58px;
                bottom: 18px;
                right: 88px;
            }

            #chatbot-launcher-label {
                bottom: 32px;
                right: 158px;
                font-size: 12px;
            }
        }
    `;

    document.head.appendChild(launcherStyle);

    // Create chatbot button
    const chatButton = document.createElement("button");

    chatButton.id = "chatbot-widget-button";
    chatButton.setAttribute(
        "aria-label",
        "Open XT Academy chatbot"
    );

    const chatIcon = `
        <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5
            8.4 8.4 0 0 1-4-.9L3 21l1.9-5.5
            a8.4 8.4 0 0 1-.9-4A8.5 8.5 0 0 1
            12.5 3H13a8.5 8.5 0 0 1 8 8v.5Z"/>
        </svg>
    `;

    const closeIcon = `
        <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M18 6L6 18M6 6l12 12"/>
        </svg>
    `;

    chatButton.innerHTML = chatIcon;

    // Create launcher label
    const launcherLabel = document.createElement("div");

    launcherLabel.id = "chatbot-launcher-label";
    launcherLabel.innerText = "Need help??";

    document.body.appendChild(launcherLabel);
    document.body.appendChild(chatButton);

    // Create chatbot iframe
    const iframe = document.createElement("iframe");

    const parentOrigin = window.location.origin;

    iframe.src =
        `${CHATBOT_URL}?parentOrigin=${encodeURIComponent(parentOrigin)}`;

    Object.assign(iframe.style, {
        position: "fixed",
        bottom: "100px",
        right: "25px",
        width: "380px",
        height: "600px",
        border: "none",
        borderRadius: "16px",
        display: "none",
        zIndex: "999998",
        boxShadow: "0 5px 30px rgba(0,0,0,0.15)"
    });

    document.body.appendChild(iframe);

    // Track iframe loading
    iframe.addEventListener("load", function () {
        iframeLoaded = true;

        if (sessionToken) {
            sendTokenToChatbot();
        }
    });

    // Send session token and branding
    function sendTokenToChatbot() {
        if (!iframeLoaded || !sessionToken) return;

        iframe.contentWindow.postMessage(
            {
                type: "WIDGET_SESSION",
                token: sessionToken,
                branding: branding,
                suggestedQuestions: suggestedQuestions
            },
            CHATBOT_URL
        );
    }

    // Toggle chatbot
    chatButton.addEventListener("click", async function () {
        const isClosed = iframe.style.display === "none";

        // Close chatbot
        if (!isClosed) {
            iframe.style.display = "none";
            chatButton.innerHTML = chatIcon;

            chatButton.setAttribute(
                "aria-label",
                "Open XT Academy chatbot"
            );

            launcherLabel.style.display = "block";
            return;
        }

        // Open chatbot
        iframe.style.display = "block";
        launcherLabel.style.display = "none";
        chatButton.innerHTML = closeIcon;

        chatButton.setAttribute(
            "aria-label",
            "Close XT Academy chatbot"
        );

        try {
            const response = await fetch(
                `${API_BASE_URL}/widget/session/${PUBLIC_WIDGET_ID}`,
                {
                    method: "POST"
                }
            );

            if (!response.ok) {
                throw new Error(
                    `Session request failed: ${response.status}`
                );
            }

            const data = await response.json();

            sessionToken = data.access_token;
            branding = data.branding;
            suggestedQuestions = data.suggested_questions || [];

            sendTokenToChatbot();

        } catch (error) {
            console.error("Chatbot widget error:", error);
        }
    });

})();
