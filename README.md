# Fasttest – Quiz Management Platform

Fasttest is a web-based quiz management platform built using Python and FastAPI. It allows teachers to create and manage tests and students to participate in timed quizzes.

## Features

- Create and publish quizzes.
- Join tests using a quiz code.
- Secure quiz management using private keys.
- Timed assessments.
- Save and restore student answers.
- Automatic test submission.
- Score calculation and result generation.
- Student leaderboard.

## Technologies

- Python 3.13+
- FastAPI
- PostgreSQL
- SQLAlchemy
- Pydantic
- HTML, CSS and JavaScript

## Requirements

- Python 3.13 or later
- PostgreSQL 17 or compatible version
- pip

## Installation

You can install Fasttest using either of the following package formats.

### Option 1: Install using the Wheel package

```bash
python -m venv venv
source venv/bin/activate
pip install fasttest-0.1.0-py3-none-any.whl
```

### Option 2: Install using the Source package

```bash
python -m venv venv
source venv/bin/activate
pip install fasttest-0.1.0.tar.gz
```

Use only one installation method.

## Database Configuration

1. Install and start PostgreSQL.
2. Create a PostgreSQL database.
3. Create a `.env` file in the directory from which you will run Fasttest.
4. Add your database connection URL:

```env
DATABASE_URL=postgresql+psycopg://USERNAME:PASSWORD@HOST:5432/DATABASE_NAME
```

Replace the placeholders with your own PostgreSQL credentials and database details.

## Create Database Tables

Run:

```bash
python -c "from app.database import create_tables; create_tables()"
```

This creates the required database tables.

## Run Fasttest

Start the application:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open your browser:

http://127.0.0.1:8000

## Project Structure

```text
fasttest/
├── app/
│   ├── main.py
│   ├── models.py
│   ├── schemas.py
│   ├── database.py
│   ├── templates/
│   └── static/
├── requirements.txt
├── pyproject.toml
├── Dockerfile
├── compose.yaml
└── README.md
```

## Package Distribution

Fasttest is distributed in two Python package formats:

- `.whl` – Wheel package
- `.tar.gz` – Source distribution

Both formats contain the Fasttest application.

## Author

Vishwajeet Biradar