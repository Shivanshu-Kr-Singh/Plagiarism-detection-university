# Plagiarism Detection System for University Learning Management Systems

A robust, multi-role **Plagiarism Detection System** designed for university Learning Management Systems (LMS). The application employs a **hybrid similarity detection engine** that combines semantic analysis, fingerprinting techniques, and Abstract Syntax Tree (AST) matching to identify plagiarism in both text and source code submissions.

## Features

* **Role-Based Access Control**

  * Dedicated dashboards for **Students**, **Teaching Assistants (TAs)**, **Instructors**, and **Administrators** with role-specific functionality.

* **Hybrid Detection Engine**

  * **Semantic Similarity:** Uses Sentence Transformers to identify paraphrased or semantically similar content.
  * **Fingerprinting & Shingling:** Detects direct copy-paste and near-duplicate text.
  * **AST-Based Code Analysis:** Compares program structure rather than syntax to identify copied source code even after modifications.

* **Concurrency-Safe Grading**

  * Implements database transactions with **row-level locking** to prevent race conditions and ensure consistency during simultaneous grading operations.

* **Modern User Interface**

  * Built with **React** and **Tailwind CSS** for a responsive and intuitive user experience.

---

## Prerequisites

Before running the project locally, ensure the following software is installed:

* Python 3.10 or later
* Node.js v18 or later
* MySQL Server

---

# 1. Database Setup

### Step 1: Create the Database

Open MySQL Workbench or the MySQL CLI and execute:

```sql
CREATE DATABASE project_db;
```

### Step 2: Import the Database Schema

Run the following command:

```bash
mysql -u root -p project_db < database_dump.sql
```

> **Note:** Ensure that your MySQL credentials match those specified in `backend/api/database.py`. By default, the application expects:
>
> * Username: `root`
> * Password: `Daksh`

---

# 2. Backend Setup

The backend is implemented using **FastAPI** and includes machine learning components for plagiarism detection.

### Step 1: Navigate to the Backend Directory

```bash
cd backend
```

### Step 2: Create and Activate a Virtual Environment

```bash
python -m venv venv
```

**Windows**

```bash
venv\Scripts\activate
```

**macOS/Linux**

```bash
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 4: Start the FastAPI Server

```bash
uvicorn api.app:app --reload
```

The backend API will be available at:

```
http://localhost:8000
```

---

# 3. Frontend Setup

The frontend is developed using **React** with **Tailwind CSS**.

### Step 1: Open a New Terminal and Navigate to the Frontend Directory

```bash
cd frontend
```

### Step 2: Install Dependencies

```bash
npm install
```

### Step 3: Start the Development Server

```bash
npm start
```

The application will automatically launch in your browser at:

```
http://localhost:3000
```

---

# Tech Stack

### Frontend

* React
* Tailwind CSS

### Backend

* FastAPI
* Python

### Database

* MySQL

### Machine Learning & Similarity Detection

* Sentence Transformers
* Fingerprinting / Shingling
* Abstract Syntax Tree (AST) Analysis

### Concurrency & Data Integrity

* Transaction Management
* Row-Level Locking

---

# Project Highlights

* Detects both textual and source code plagiarism.
* Identifies paraphrased content using semantic embeddings.
* Uses structural code comparison through AST matching.
* Prevents grading conflicts with concurrency-safe database operations.
* Supports multiple user roles with secure access control.
* Provides a modern, responsive interface for an improved user experience.
