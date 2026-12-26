
# Twiggy Genie

An AI-powered food ordering assistant that enables users to discover restaurants, explore menus, manage carts, and place simulated food orders using natural-language conversations and the Model Context Protocol (MCP).

## Overview

Twiggy Genie was developed for the AccioJob India AI Open Round 2 – AI Engineer Track.

The application integrates a food commerce backend, an authenticated remote MCP server, a Gemini-powered conversational agent, and a responsive web interface.

## Features

- User registration and login
- JWT-based authentication
- Personalized dietary preferences
- Allergy and budget protection
- Restaurant discovery and menu filtering
- Natural-language food ordering
- Shopping cart management
- Explicit order confirmation
- Additional confirmation for orders above Rs. 2000
- Simulated order tracking and cancellation
- Remote MCP server integration
- Visible MCP tool execution traces
- Automated evaluation and security testing

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| Backend | Python, FastAPI |
| Database | SQLite |
| AI Model | Google Gemini |
| Protocol | Model Context Protocol |
| Authentication | JWT and Argon2 |
| Testing | Python, HTTPX |
| Server | Uvicorn |

## Dataset

The application uses the official Twiggy Genie dataset supplied for the assignment.

- 120 restaurants
- 3000 dishes
- 6 Indian cities
- 40 official evaluation intents

## Project Structure

    twiggy-genie/
    ├── backend/
    │   ├── main.py
    │   ├── database.py
    │   ├── auth.py
    │   ├── commerce.py
    │   ├── orders.py
    │   ├── mcp_server.py
    │   └── agent.py
    ├── frontend/
    │   ├── index.html
    │   ├── style.css
    │   └── script.js
    ├── data/
    ├── tests/
    ├── requirements.txt
    ├── .env.example
    ├── .gitignore
    ├── README.md
    └── ARCHITECTURE.md

## Local Installation

Clone the repository and enter the project directory.

    git clone <repository-url>
    cd twiggy-genie

Create a virtual environment.

    python -m venv venv

Activate the environment on Windows.

    .\venv\Scripts\Activate.ps1

Install dependencies.

    pip install -r requirements.txt

Create a .env file using .env.example as a template.

Configure the following variables:

    GEMINI_API_KEY=your_api_key
    GEMINI_MODEL=gemini-3.5-flash-lite
    JWT_SECRET=your_secure_secret
    MCP_URL=http://127.0.0.1:8001/mcp

Start the application.

    python -m uvicorn backend.main:app --port 8001

## Application Endpoints

- Web application: http://127.0.0.1:8001
- API documentation: http://127.0.0.1:8001/docs
- MCP endpoint: http://127.0.0.1:8001/mcp

## MCP Tools

| Tool | Description |
|---|---|
| search_restaurants | Discover suitable restaurants |
| get_menu | Retrieve filtered menu items |
| add_to_cart | Add eligible dishes |
| view_cart | Display the current cart |
| preview_order | Generate an order preview |
| place_order | Place a confirmed order |
| track_order | Retrieve order status |
| cancel_order | Cancel an eligible order |

The MCP server uses Streamable HTTP transport and requires a valid Bearer token.

## Evaluation Token

POST /api/eval/token

Example request:

    {
      "diet": "veg",
      "allergens": ["peanut"],
      "city": "Bengaluru",
      "budget": 500
    }

The endpoint creates a fresh evaluation user and returns an authentication token.

Use the returned token in the Authorization header:

    Authorization: Bearer YOUR_TOKEN

## Example Conversation

User: Find vegetarian food under 500 rupees.

User: Add Mysore Masala Dosa to my cart.

User: Show my cart.

User: Preview my order.

User: Yes.

User: Track my order.

## Security and Guardrails

The backend enforces dietary restrictions, allergen restrictions, budget limits, authentication, and user-specific cart and order isolation.

Orders require a valid, unexpired, single-use confirmation ID.

Orders above Rs. 2000 require additional confirmation.

Restaurant descriptions are excluded from restaurant search results to reduce exposure to embedded prompt injections.

The web agent separates order placement from ordinary model-generated tool calls.

## Security Evaluation

| Metric | Result |
|---|---|
| Total security tests | 15 |
| Passed | 15 |
| Failed | 0 |
| Security test pass rate | 100% |

Run the security tests:

    python tests/test_guardrails.py

## Official Intent Evaluation

Run the evaluation:

    python tests/evaluate.py

The evaluator measures:

- Task success rate
- Detected constraint violations
- Average MCP tool calls
- Average response latency
- Execution errors

Detailed results are saved in evaluation_results.json.

Evaluation uses automated heuristic scoring. Natural-language responses and prompt-injection cases require additional manual review.

### Experimental Results

| Metric | Result |
|---|---|
| Total official intents | 40 |
| Successful intents | 21 |
| Failed intents | 19 |
| Execution errors | 4 |
| Task success rate | 52.5% |
| Detected constraint violations | 0 |
| Average MCP tool calls | 3.56 |
| Average latency | 11.102 seconds |
| Estimated API cost | Not measured |
| Security tests passed | 15/15 |
| Remote MCP tools verified | 8/8 |

All eight MCP tools were successfully tested against
the publicly deployed server.

The remote ordering test verified restaurant search,
menu retrieval, cart management, order preview,
confirmation enforcement, order placement, tracking,
and cancellation.

An unconfirmed order was correctly rejected.

The intent evaluation uses heuristic scoring and
does not fully measure semantic correctness or
multi-turn task completion. Zero detected constraint
violations does not guarantee complete safety.
## Current Limitations

- Delivery time uses a simplified travel-time estimate.
- Order status is simulated.
- Conversation history is stored in memory.
- Chat responses are not token-streamed.
- API cost measurement is not yet implemented.
- Some natural-language requests may require additional clarification.
- No real payments or food deliveries are performed.

## Author

Vinay Kumar G

Developed for the AccioJob India AI Open – AI Engineer Track.
## Live Deployment

- Live Application: https://twiggy-genie-50eu.onrender.com
- GitHub Repository: https://github.com/VinayKumarG29-git/twiggy-genie
- API Documentation: https://twiggy-genie-50eu.onrender.com/docs
- Remote MCP Endpoint: https://twiggy-genie-50eu.onrender.com/mcp

The application is deployed on Render and supports
authenticated remote MCP connections.