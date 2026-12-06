# Healthcare SQL Chatbot API

FastAPI backend for turning a question about the `pharma` PostgreSQL schema into
a read-only query and returning the result as columns and rows. The orchestrator
calls the text-to-SQL agent, validates and caps its query, then asks PostgreSQL
for the results.

## Configuration

Create a local `.env` file (never commit it) with:

```dotenv
AWS_DEFAULT_REGION=your-aws-region
MODEL_ID=your-bedrock-model-id
DB_HOST=your-rds-endpoint
DB_PORT=5432
DB_NAME=postgres
DB_USER=your-read-only-database-user
DB_PASSWORD=your-database-password
MAX_QUERY_ROWS=100
```

AWS authentication uses the standard boto3 credential chain (environment
variables, AWS profile, or IAM role). The database user should have `SELECT`
permissions only on the required tables.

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
The frontend sends requests to `http://127.0.0.1:8000`; override this with
`VITE_API_BASE_URL` in `frontend/.env.local` when needed. The backend allows
both local Vite origins by default. Configure `CORS_ORIGINS` as a comma-separated
list when hosting the frontend elsewhere.

Open `http://127.0.0.1:8000/docs` to test the backend Swagger API directly.
Submit a `POST /query` request such as:

```json
{
  "question": "List active drugs and their therapeutic areas"
}
```

The response includes the generated SQL, column names, row objects, row count,
and a human-readable `insight` based on the question and returned table.
Queries are restricted to one `SELECT` over the five `pharma` tables,
run in a read-only transaction, limited to 100 rows by default, and stopped
after 10 seconds. Set `MAX_QUERY_ROWS` to adjust the row cap.

The LangGraph workflow runs the guardrails, text-to-SQL, database, and insight
nodes for in-scope requests. The insight agent receives the original question
and returned table and adds a concise, factual `insight` to the response.
Prompt files are stored in `app/prompts/`; the text-to-SQL prompt and
`pharma_schema.json` are loaded at runtime. Out-of-scope requests return a scope
notice without reaching the SQL agent, database, or insight agent:

```json
{
  "blocked": true,
  "message": "Hello, I can only help you with the Pharma and Healthcare DB Insight Queries."
}
```
