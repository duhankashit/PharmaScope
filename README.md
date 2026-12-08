# Healthcare SQL Chatbot API

![PharmaScope chat sample with a pie chart, satisfaction scores, and SQL](./docs/images/sample-chat-response.png)

## Architecture

![PharmaScope AWS architecture: frontend and backend ECS services with Bedrock, RDS, and DynamoDB](./docs/images/pharmascope-aws-architecture.svg)

FastAPI backend for turning a question about the `pharma` PostgreSQL schema into
a read-only query and returning the result as columns and rows. The orchestrator
calls the text-to-SQL agent, validates and caps its query, then asks PostgreSQL
for the results.

## Configuration

Create a local `.env` file (never commit it) with:

```dotenv
AWS_DEFAULT_REGION=your-aws-region
MODEL_ID=your-bedrock-model-id
SQL_MODEL_ID=your-text-to-sql-bedrock-model-id
DB_HOST=your-rds-endpoint
DB_PORT=5432
DB_NAME=postgres
DB_USER=your-read-only-database-user
DB_PASSWORD=your-database-password
MAX_QUERY_ROWS=100
DYNAMODB_TABLE_NAME=your-conversation-table
DEFAULT_USER_ID=kashit
DEFAULT_USER_NAME=kashit
DEFAULT_USER_EMAIL=your-login-email
DEFAULT_USER_PASSWORD_HASH=pbkdf2_sha256$600000$base64-salt$base64-hash
SESSION_SECRET=generate-a-long-random-secret
COOKIE_SECURE=false
```

AWS authentication uses the standard boto3 credential chain (environment
variables, AWS profile, or IAM role). The database user should have `SELECT`
permissions only on the required tables. `DEFAULT_USER_PASSWORD_HASH` is a
PBKDF2-SHA256 hash; keep the raw password out of source control. The local
`.env` already contains the configured default login and a generated session
secret. For production HTTPS, set `COOKIE_SECURE=true` and set `CORS_ORIGINS`
to the exact frontend origins.

The DynamoDB table must use string partition key `userid` and string sort key
`conversationid`. Grant the backend AWS identity `dynamodb:GetItem`,
`dynamodb:Query`, and `dynamodb:UpdateItem` for this table. Each item stores a
conversation's turns, including user and AI messages, SQL, result columns/rows,
and UTC date and time.

## Run locally

Start the backend in one terminal:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

Start the React frontend in a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the frontend URL printed by Vite (normally `http://localhost:5173`).
The Vite development server proxies `/api` to the backend on port `8000`, so
the login cookie remains same-origin in local development. Set
`VITE_API_BASE_URL` in `frontend/.env.local` when deploying the frontend and API
separately. Configure `CORS_ORIGINS` as a comma-separated list of exact
frontend origins when cross-origin hosting is required.

Open `http://127.0.0.1:8000/docs` to test the backend Swagger API directly.
Submit a `POST /query` request such as:

```json
{
  "question": "List active drugs and their therapeutic areas"
}
```

## Sample conversation

**Question:** Show drug counts by therapeutic area

**Answer:** There are 5 therapeutic areas with their respective drug counts as
follows: Neurology has 27 drugs, Cardiology has 25 drugs, Immunology has 23
drugs, Oncology has 22 drugs, and Diabetes has 13 drugs.

**Chart:** Pie chart, enabled by the user

| Therapeutic area | Drug count |
| --- | ---: |
| Neurology | 27 |
| Cardiology | 25 |
| Immunology | 23 |
| Oncology | 22 |
| Diabetes | 13 |

**SQL satisfaction:** 90/100  
**Answer satisfaction:** 80/100

```sql
SELECT therapeutic_area, COUNT(*) AS drug_count
FROM pharma.drugs
GROUP BY therapeutic_area
ORDER BY drug_count DESC
LIMIT 100;
```

Sign in to the frontend with the configured default account. The sidebar can
start a new chat or reopen one of the user's saved conversations.

The response includes the generated SQL, column names, row objects, row count,
a human-readable `insight`, and an `evaluation` object with SQL and answer
satisfaction scores from 0 to 100. If evaluation is unavailable, the answer
still returns with an `evaluation_error` notice.
When the rows contain distinct category labels and non-negative numeric values,
the response also includes `chart_data` with category/value columns, labels,
values, and truncation metadata. The frontend displays an off-by-default chart
toggle with pie and bar options for each answer; chart data is saved with the
conversation.
Queries are restricted to one `SELECT` over the five `pharma` tables,
run in a read-only transaction, limited to 100 rows by default, and stopped
after 10 seconds. Set `MAX_QUERY_ROWS` to adjust the row cap.

The LangGraph workflow runs guardrails, text-to-SQL, database, insight, and
evaluation nodes for in-scope requests. `SQL_MODEL_ID` is used only for SQL
generation; guardrails, insight generation, and evaluation use `MODEL_ID`.
Evaluation receives the question, SQL, answer, and result metadata (column
names and row count), but not raw result rows.
Prompt files are stored in `app/prompts/`; the text-to-SQL prompt and
`pharma_schema.json` are loaded at runtime. Out-of-scope requests return a scope
notice without reaching the SQL agent, database, or insight agent:

```json
{
  "blocked": true,
  "message": "Hello, I can only help you with the Pharma and Healthcare DB Insight Queries."
}
```
