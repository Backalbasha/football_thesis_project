# AI Football Analytics Platform

This project is a comprehensive football data platform (similar to Flashscore) enhanced with an AI-driven prediction engine for match tips. It uses a Python/FastAPI backend, a PostgreSQL database, and a React frontend.

## Repository
**Repository Link (Public):** https://github.com/Backalbasha/football_thesis_project.git

---

## Application Build Steps

1. **Install Prerequisites:**
   * Python 3.10+
   * Node.js (v18+)
   * PostgreSQL (or Docker for the database container)

2. **Clone the Repository:**
   ```bash
   git clone https://github.com/Backalbasha/football_thesis_project.git
   cd football_thesis_project
   ```

3. **Configure Environment Variables (Secrets):**
   This project uses a `.env` file to securely manage API keys and passwords. Create a file named `.env` in the root folder with the following contents:
   ```env
   BZZOIRO_API_KEY=your_api_key_here
   DB_PASS=your_database_password_here
   ```

4. **Install Python Dependencies (Backend):**
   ```bash
   pip install fastapi uvicorn sqlalchemy psycopg2-binary python-dotenv requests
   ```

5. **Build the React Frontend:**
   The frontend is built using React and Vite. You must build the production bundle, which the FastAPI backend will automatically serve.
   ```bash
   cd bzzoiro_platform/frontend-react
   npm install
   npm run build
   cd ../../
   ```
   *(Note: The `npm run build` command compiles the React code and outputs it to `bzzoiro_platform/frontend/dist/`)*

---

## Application Installation and Launch Steps

1. **Start and Initialize the Database:**
   Because the database is stored locally, any new installation will start with an **empty database**.
   * Ensure your PostgreSQL server is running (e.g., `docker start pg_football`).
   * Initialize the 27 tables by running the schema setup script:
     ```bash
     py bzzoiro_platform/db/setup.py
     ```
   * *Optional:* To populate the database with real match data, you can run the harvester scripts:
     ```bash
     py bzzoiro_platform/harvester/harvest.py
     ```

2. **Launch the Application Server:**
   Return to the root directory and start the FastAPI server.
   ```bash
   py start.py
   ```
   This unified startup script verifies database connectivity and boots up the `uvicorn` server on port 8000.

3. **Access the Web Interface:**
   Open your web browser and navigate to:
   **http://localhost:8000**

   * Depending on how much data you harvested, the live matches, upcoming fixtures, and AI predictions will become fully functional.
