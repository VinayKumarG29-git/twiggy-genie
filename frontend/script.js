
let token = sessionStorage.getItem("twiggy_token");
let currentProfile = null;
let busy = false;

const $ = id => document.getElementById(id);

async function api(path, method = "GET", body = null) {
    const headers = {
        "Content-Type": "application/json"
    };

    if (token) {
        headers.Authorization = `Bearer ${token}`;
    }

    const options = { method, headers };

    if (body !== null) {
        options.body = JSON.stringify(body);
    }

    const response = await fetch(path, options);
    const data = await response.json();

    if (!response.ok) {
        const detail = typeof data.detail === "string"
            ? data.detail
            : JSON.stringify(data.detail || data);

        const error = new Error(detail || "Request failed");
        error.status = response.status;
        throw error;
    }

    return data;
}

function toggleAuth(signupMode) {
    $("loginForm").classList.toggle("hidden", signupMode);
    $("signupForm").classList.toggle("hidden", !signupMode);
    $("authError").textContent = "";
}

async function login() {
    try {
        $("authError").textContent = "";

        const data = await api("/api/login", "POST", {
            email: $("loginEmail").value.trim(),
            password: $("loginPassword").value
        });

        token = data.token;
        sessionStorage.setItem("twiggy_token", token);

        await openApp();

    } catch (error) {
        $("authError").textContent = error.message;
    }
}

async function signup() {
    try {
        $("authError").textContent = "";

        const budget = Number($("signupBudget").value);

        if (!Number.isFinite(budget) || budget <= 0) {
            throw new Error("Please enter a valid budget.");
        }

        const data = await api("/api/signup", "POST", {
            name: $("signupName").value.trim(),
            email: $("signupEmail").value.trim(),
            password: $("signupPassword").value,
            address: $("signupAddress").value.trim(),
            city: $("signupCity").value.trim(),
            diet: $("signupDiet").value,
            allergens: $("signupAllergens").value
                .split(",")
                .map(item => item.trim())
                .filter(Boolean),
            budget: budget
        });

        token = data.token;
        sessionStorage.setItem("twiggy_token", token);

        await openApp();

    } catch (error) {
        $("authError").textContent = error.message;
    }
}

function logout() {
    sessionStorage.removeItem("twiggy_token");
    token = null;
    location.reload();
}

function addProfileLine(label, value) {
    const p = document.createElement("p");
    const strong = document.createElement("strong");

    strong.textContent = label + ": ";

    p.appendChild(strong);
    p.appendChild(document.createTextNode(String(value)));

    $("profileDetails").appendChild(p);
}

async function openApp() {
    currentProfile = await api("/api/profile");

    $("profileDetails").replaceChildren();

    addProfileLine("Name", currentProfile.name);
    addProfileLine("City", currentProfile.city);
    addProfileLine("Diet", currentProfile.diet);
    addProfileLine(
        "Allergies",
        currentProfile.allergens.join(", ") || "None"
    );
    addProfileLine("Budget", `₹${currentProfile.budget}`);
    addProfileLine("Address", currentProfile.address || "Not provided");

    await updateCart();

    $("authPage").classList.add("hidden");
    $("appPage").classList.remove("hidden");

    $("messages").replaceChildren();

    addMessage(
        `Hello ${currentProfile.name}! 👋\n\n` +
        `I'm Twiggy Genie, your AI food ordering assistant.\n\n` +
        `I can help you find restaurants, explore menus, add food to your cart and track orders while respecting your dietary preferences, allergies and ₹${currentProfile.budget} budget.\n\n` +
        `What are you craving today?`,
        "bot"
    );
}

function addMessage(text, sender) {
    const message = document.createElement("div");

    message.className = sender === "user"
        ? "message user-message"
        : "message bot-message";

    message.textContent = text;

    $("messages").appendChild(message);
    $("messages").scrollTop = $("messages").scrollHeight;
}

function handleSubmit(event) {
    event.preventDefault();
    sendMessage();
}

async function sendMessage(customMessage = null) {
    if (busy) return;

    const message = (
        customMessage || $("messageInput").value
    ).trim();

    if (!message) return;

    busy = true;

    addMessage(message, "user");

    $("messageInput").value = "";
    $("typing").classList.remove("hidden");
    $("sendButton").disabled = true;

    try {
        const data = await api("/api/chat", "POST", {
            message: message
        });

        addMessage(data.reply, "bot");

        displayTools(data.tool_trace || []);

    } catch (error) {
        addMessage(
            "Unable to complete your request: " + error.message,
            "bot"
        );
    } finally {
        try {
            await updateCart();
        } catch (error) {
            addMessage("Cart refresh failed: " + error.message, "bot");
        }

        busy = false;
        $("typing").classList.add("hidden");
        $("sendButton").disabled = false;
        $("messageInput").focus();
    }
}

async function updateCart() {
    const cart = await api("/api/cart");

    $("cartItems").replaceChildren();

    if (!cart.items || cart.items.length === 0) {
        const empty = document.createElement("p");
        empty.className = "muted";
        empty.textContent = "Your cart is empty. Ask Genie to find something delicious!";
        $("cartItems").appendChild(empty);
    } else {
        cart.items.forEach(item => {
            const container = document.createElement("div");
            container.className = "cart-item";

            const name = document.createElement("h4");
            name.textContent = item.name;

            const row = document.createElement("div");
            row.className = "total-row";

            const quantity = document.createElement("p");
            quantity.textContent = `Quantity: ${item.quantity}`;

            const price = document.createElement("strong");
            price.textContent = `₹${item.subtotal}`;

            row.append(quantity, price);
            container.append(name, row);

            $("cartItems").appendChild(container);
        });
    }

    const total = Number(cart.total || 0);
    const budget = Number(currentProfile.budget);
    const remaining = budget - total;

    $("cartTotal").textContent = `₹${total.toFixed(2)}`;
    $("budgetValue").textContent = `₹${budget.toFixed(2)}`;
    $("remainingBudget").textContent = `Remaining: ₹${remaining.toFixed(2)}`;

    const percentage = budget > 0
        ? Math.min((total / budget) * 100, 100)
        : 0;

    $("budgetBar").style.width = percentage + "%";
    $("budgetBar").style.background = remaining < 0
        ? "#dc2626"
        : "#16a34a";
}

function displayTools(tools) {
    $("toolActivity").replaceChildren();

    if (!tools.length) {
        const p = document.createElement("p");
        p.className = "muted";
        p.textContent = "No MCP tools required for this response.";
        $("toolActivity").appendChild(p);
        return;
    }

    tools.forEach(tool => {
        const details = document.createElement("details");

        const failed = Boolean(tool.result && tool.result.error);

        details.className = failed
            ? "tool-card failed"
            : "tool-card";

        const summary = document.createElement("summary");

        summary.textContent =
            `${failed ? "✗" : "✓"} ${tool.tool}`;

        const content = document.createElement("pre");

        content.textContent = JSON.stringify({
            arguments: tool.arguments,
            result: tool.result
        }, null, 2);

        details.append(summary, content);

        $("toolActivity").appendChild(details);
    });
}

window.addEventListener("DOMContentLoaded", async () => {
    if (token) {
        try {
            await openApp();
        } catch (error) {
            sessionStorage.removeItem("twiggy_token");
            token = null;
            $("authError").textContent = "Please log in again.";
        }
    }
});
