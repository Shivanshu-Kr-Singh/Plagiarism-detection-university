# Plagiarism-detection-university
# Similarity Check (Plagiarism Detection System)

A robust, multi-role Plagiarism Detection System designed for University Learning Management Systems. It utilizes a hybrid scoring engine (Semantic Encodings, Fingerprinting/Shingling, and Abstract Syntax Tree matching) to detect copied text and source code across student submissions.

## Features
*   **Role-Based Access**: Dedicated dashboards for Students, TAs, Instructors, and Admins.
*   **Hybrid ML Engine**: Detects copy-pasting, paraphrasing (via Sentence Transformers), and code structure matching (via ASTs).
*   **Concurrency Handling**: Advanced database transactions with row-level locking to prevent race conditions during grading.
*   **Rich UI**: Modern React frontend with Tailwind CSS.

## Prerequisites
To run this project locally, you will need:
*   [Python 3.10+](https://www.python.org/downloads/)
*   [Node.js (v18+)](https://nodejs.org/)
*   [MySQL Server](https://dev.mysql.com/downloads/mysql/)

---

## 1. Database Setup

1. Open your MySQL client (e.g., MySQL Workbench or CLI).
2. Create the database:
   ```sql
   CREATE DATABASE project_db;
   ```
3. Import the provided database schema and routines:
   ```bash
   mysql -u root -p project_db < database_dump.sql
   ```
*(Note: Ensure your MySQL credentials match those in `backend/api/database.py`. By default, it expects user `root` and password `Daksh`.)*

---

## 2. Backend Setup

The backend is built with FastAPI and requires several Machine Learning libraries.

1. Open a terminal and navigate to the `backend` folder:
   ```bash
   cd backend
   ```
2. Create and activate a Python virtual environment:
   ```bash
   python -m venv venv
   
   # Windows
   venv\Scripts\activate
   # macOS/Linux
   source venv/bin/activate
   ```
3. Install the required libraries:
   ```bash
   pip install -r requirements.txt
   ```
4. Start the FastAPI server:
   ```bash
   uvicorn api.app:app --reload
   ```
The backend API will now be running on `http://localhost:8000`.

---

## 3. Frontend Setup

The frontend is a React application utilizing Tailwind CSS.

1. Open a **new** terminal window and navigate to the `frontend` folder:
   ```bash
   cd frontend
   ```
2. Install all Node.js dependencies:
   ```bash
   npm install
   ```
3. Start the development server:
   ```bash
   npm start
   ```
The web application will open automatically in your browser at `http://localhost:3000`.
