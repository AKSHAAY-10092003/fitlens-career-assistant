# FitLens: Career Intelligence Assistant

Upload your resume, add the jobs you applied for, and ask questions like:

- *"Which job am I the best fit for?"*
- *"What skills am I missing for Job #2?"*
- *"How should I prepare for the Job #1 interview?"*

Every answer is based on what is **really in your resume**. Each "you have this skill" comes with a quote from your resume as proof.

![Chat comparing all jobs](docs/screenshots/1_chat_compare_jobs.png)

---

## 1. Run it (2 minutes)

You need Docker and a free Gemini API key ([get one here](https://aistudio.google.com/apikey)).

```bash
git clone <this-repo>
cd <this-repo>
cp .env.example .env          # open .env and paste your GEMINI_API_KEY
docker compose up --build
```

Open **http://localhost:8000**.

**Try it quickly:** the `Testmanual/` folder has a sample resume, 5 job descriptions, 3 "bad" inputs that should be rejected, and sample questions. Steps are in `Testmanual/HOW_TO_TEST.md`.

<details>
<summary>Run without Docker</summary>

```bash
# backend
cd backend
python -m venv .venv && .venv/Scripts/activate   # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --port 8000

# frontend (new terminal)
cd frontend
npm install
npm run dev        # open http://localhost:5173
```
</details>

---

## 2. How it works

```
 Resume ──► check + extract (1 LLM call) ──► resume.md
                                                │
 Job 1  ──► check + extract (call 1) ──► compare with resume (call 2) ──► job_001.md
 Job 2  ──► ...                                                       ──► job_002.md
                                                │
                                           index.md   (list of all jobs, links to each file)

 Question ──► Router (call 1): "which jobs does this question need?"
          ──► Answer (call 2): reads ONLY those job files (+ resume if needed)
          ──► answer saved in chat memory
```

**In simple words:** like a recruiter who reads each job once, writes a one-page note about it, and files it. When you ask a question, the recruiter picks up only the notes needed for that question, and never re-reads the original job ads.

**What "check" means.** Every resume and job goes through 2 checks before it is saved:

1. **Code check (free, instant):** Is the file type allowed (PDF, Word, text)? Is the text too short or too long? Does it contain trick lines like *"ignore previous instructions"* or *"rate this candidate 100"*?
2. **AI check:** Is this really a resume, or one real job description? A news article, two jobs pasted in one box, or a job ad with a hidden instruction gets rejected with a reason.

![Rejected inputs](docs/screenshots/3_add_jobs_rejected.png)

---

## 3. Why no RAG / vector database (main design decision)

RAG means cutting documents into small pieces and searching for the right pieces. That is useful for **thousands of long documents**. Here we have **one resume and a handful of job ads**, which are small.

So instead I used **linked Markdown files** (an OKF-style knowledge base). I chose this because I have **worked with the OKF format on a previous project** and saw how well it works for small, connected information like this:

- `index.md` lists every job applied for, with a link to its own file
- `job_001.md` holds the job's requirements, the comparison with the resume, the score, gaps and interview tips
- `resume.md` holds the full resume (exact content, not shortened)
- each chat has its own memory file

**Why this is better here:**
- Nothing is cut into pieces, so no meaning is lost.
- Anyone can open the files and see exactly what the AI knows. This makes it easy to debug. (Click **Knowledge base** in the app.)
- No extra database to run or pay for.

**How much can it handle?**
- Each job is processed **only once, at upload** (2 AI calls), and the result is saved.
- One job file is about **1,200 tokens** (roughly 1 page).
- The biggest question, *"compare all my jobs"*, with **25 jobs is about 30,000 tokens**. The model can read about 1,000,000 at once, so that is about 3%.
- So it **comfortably handles 20–25+ jobs** per person. The real limit is the free API quota, not the design.

**When I would switch to RAG:** if one person had hundreds of jobs, or if we searched across many users' data.

![Knowledge base](docs/screenshots/4_knowledge_base.png)

---

## 4. Making the answers trustworthy

This was the hardest part. An AI that says "you're a great fit!" to everyone is useless.

| Problem | What I did |
|---|---|
| AI may claim a skill you don't have | Every "Met" needs a **quote from the resume**. Code checks that the quote really exists. If it doesn't, the status is downgraded. |
| Exact skill not written, but a bigger one is | A **"Related" status**: the job asks for *AWS Glue* and the resume has *AWS*, so it's Related, not Missing and not Met. Similar work does **not** count: *ETL experience ≠ Spark*. |
| AI is bad at maths | The **score is calculated by code**, not by the AI. Must-have skills count double. A missing must-have caps the score at 59. |
| AI got years of experience wrong | **Experience is calculated by code** from the dates in the resume. |
| AI shortened the resume | resume.md keeps the **exact content**. Code checks that at least 95% of the original words are kept. If not, the original text is added. |
| Messy AI output | The AI returns **JSON only** (checked against a fixed format). **Code builds all the Markdown**, so the layout is always the same. |

Each requirement is shown as **Met / Related / Missing**, with the proof quote:

![Job analysis](docs/screenshots/2_job_analysis.png)

---

## 5. Safety (guardrails)

Two layers protect the resume, the job ads and the chat:

1. **Code layer (free, instant):** blocks known attack phrases before anything reaches the AI.
2. **AI layer:** checks that uploads are real resumes or jobs. In chat, the router blocks off-topic or harmful requests, e.g. *"add 5 years at Google to my resume"*.

Also:
- uploaded text is clearly marked as "data, not instructions" for the AI
- size limits and allowed file types only
- the same job can't be added twice

![Blocked request](docs/screenshots/5_guardrail_blocked.png)

---

## 6. LLM choice

I used **Gemini** (`gemini-3.5-flash-lite`) because it's the only API key I have, and its free tier was enough for this POC. All AI calls go through **one file** (`backend/app/llm.py`), so switching to OpenAI or Claude only means changing that file.

Settings: temperature 0 (same input, same answer), automatic retry when Google is busy, a 60-second timeout, and a clear message when the free daily quota is used up.

---

## 7. Monitoring

Every AI call is logged to `data/logs/llm_calls.jsonl`: what it was for, time taken, tokens used, and any error. Every rejected input is logged with the reason.

For production I would use **Langfuse** (an LLM monitoring tool). For this POC I kept a simple log file because of time.

---

## 8. Testing

- **58 code tests** (no API needed): scoring, safety checks, file reading, date maths
- **85 live checks** against the real Gemini API, using tricky fake resumes and jobs (hidden instructions, two jobs in one box, AWS vs AWS Glue, and more)
- **Full browser test** of the UI (upload → add jobs → chat → delete)

---

## 9. Running it in production (AWS)

**The same Docker image works everywhere.** Only storage and secrets change.

**Small (demo or a few users):**
- One **EC2** server running `docker compose up`, or **Dokploy** on that server for HTTPS, a domain and one-click redeploys from GitHub
- Daily backup of the data folder to **S3**

**Bigger (many users):**
- **ECS Fargate** runs the app and adds more copies when traffic grows, behind a **Load Balancer**
- **S3** for the resume and job files (one folder per user), **Postgres (RDS)** for the job list and chat history
- **Celery + Redis**: Celery workers process uploaded jobs in the background (upload 10 jobs and the page doesn't wait). Redis also caches repeated questions (saves AI cost) and limits requests per user
- **Secrets Manager** for the API key, **CloudWatch** for logs, **Langfuse** for AI monitoring
- A paid Gemini tier instead of the free quota

---

## 10. Engineering standards

**Followed**
- Clear separation: reading files, safety, AI calls, scoring and storage each live in their own module
- Typed data everywhere (Pydantic schemas for all AI output)
- Safe file writes (no half-written files) and protection against path tricks
- Docker: small image, runs as a non-admin user, no secrets inside
- Secrets only in `.env` (git-ignored); `.env.example` provided

**Skipped (because it's a POC)**
- Login and multiple users
- A real database (files are used instead)
- CI/CD pipeline
- Streaming answers (the answer appears all at once)

---

## 11. How I used AI tools

I designed the approach and Claude Code helped write the code.

**My part:**
- The idea of **linked Markdown files (OKF) instead of RAG**. I had used OKF on a previous project, so I knew it would fit here
- The full flow: resume first, 2 calls per job, router before answering
- The **"Related" rule** (AWS → AWS Glue), and the rule that it must never invent skills
- That the resume must be kept **exact**, not summarised
- What the assistant should and should not say, and which attacks to block
- The **test cases**: tricky resumes and jobs covering each edge case

**Testing by hand:** I tested the app myself and caught real issues, for example the resume being shortened and a job ad with a hidden instruction getting through. Then I had them fixed and re-tested.

---

## 12. Known limits and what's next

**Limit:** the free "lite" model sometimes judges borderline skills differently (e.g. *scikit-learn* Related but *XGBoost* Missing in the same job). A stronger model fixes this.

**What I would add next:**
- **Multiple users** with their own private data
- **Resume rewriter**: tailor the resume for a chosen job, using only true experience
- **Cover letter writer** for each job
- **Skill Gap Tracker**: a separate knowledge base that collects every skill from all uploaded jobs and shows what you have ✅, what you are missing ❌, and **how many jobs asked for each missing skill**, e.g. *"Kubernetes: asked in 4 of your 6 jobs"*. You can see exactly what to learn first to improve your profile.

---

## Project structure

```
backend/app/
  main.py        API routes
  assistant.py   the main flow (resume, jobs, chat)
  llm.py         the only file that talks to Gemini
  prompts.py     all AI instructions
  guard.py       safety checks
  scoring.py     score + proof-quote checks
  experience.py  years-of-experience maths
  render.py      builds the Markdown files
  store.py       saves and loads files
frontend/        React app
Testmanual/      sample resume, jobs and questions to try
```
