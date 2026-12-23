
import os
import sqlite3
from flask import Flask, request, redirect, url_for, render_template_string, flash

app = Flask(__name__)
app.secret_key = "library-secret-key"

# Database location
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "library.db")


# Connect to database
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# Create books table
def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            isbn TEXT UNIQUE NOT NULL,
            status TEXT DEFAULT 'Available'
        )
    """)
    conn.commit()
    conn.close()


# HTML page
PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Library Book Tracker</title>
    <style>
        body {
            font-family: Arial;
            background: #f2f4f8;
            margin: 40px;
        }
        .container {
            background: white;
            padding: 25px;
            border-radius: 10px;
            max-width: 900px;
            margin: auto;
        }
        input, button {
            padding: 10px;
            margin: 5px;
        }
        button {
            background: #2563eb;
            color: white;
            border: none;
            cursor: pointer;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
        }
        th, td {
            padding: 12px;
            border: 1px solid #ddd;
            text-align: left;
        }
        th {
            background: #dbeafe;
        }
        .message {
            color: green;
        }
    </style>
</head>
<body>
<div class="container">

    <h1>Library Book Tracker</h1>
    <h3>Library Dashboard</h3>

<div style="
    display:flex;
    gap:20px;
    margin:20px 0;
">

    <div style="background:#dbeafe;padding:20px;">
        <h3>Total Books</h3>
        <h2>{{ total }}</h2>
    </div>

    <div style="background:#dcfce7;padding:20px;">
        <h3>Available Books</h3>
        <h2>{{ available_count }}</h2>
    </div>

    <div style="background:#fee2e2;padding:20px;">
        <h3>Issued Books</h3>
        <h2>{{ issued_count }}</h2>
    </div>

</div>
    <h3>Add a New Book</h3>

    <form action="/add" method="POST">
        <input name="title" placeholder="Book Title" required>
        <input name="author" placeholder="Author" required>
        <input name="isbn" placeholder="ISBN" required>
        <button type="submit">Add Book</button>
    </form>

    {% for message in get_flashed_messages() %}
        <p class="message">{{ message }}</p>
    {% endfor %}

    <h2>Search Library Books</h2>

<form method="GET" action="/">
    <input
        type="text"
        name="q"
        placeholder="Search by title or author"
        value="{{ q }}"
    >
    <button type="submit">Search</button>
</form>

<p>
    <a href="/?available=1">View Available Books</a> |
    <a href="/">View All Books</a>
</p>

<h2>Library Books</h2>

    <table>
        <tr>
            <th>ID</th>
            <th>Title</th>
            <th>Author</th>
            <th>ISBN</th>
            <th>Status</th>
            <th>Action</th>
        </tr>

        {% for book in books %}
        <tr>
            <td>{{ book.id }}</td>
            <td>{{ book.title }}</td>
            <td>{{ book.author }}</td>
            <td>{{ book.isbn }}</td>
            <td>{{ book.status }}</td>
            <td>
                {% if book.status == 'Available' %}
                <form action="/issue/{{ book.id }}" method="POST">
                    <button type="submit">Issue</button>
                </form>
                {% else %}
                <form action="/return/{{ book.id }}" method="POST">
                    <button type="submit">Return</button>
                </form>
                {% endif %}
            </td>
        </tr>
        {% endfor %}
    </table>

</div>
</body>
</html>
"""


# Home page - display books


@app.route("/")
def home():
    q = request.args.get("q", "").strip()
    available = request.args.get("available") == "1"

    conn = get_db()

    sql = "SELECT * FROM books WHERE 1=1"
    params = []

    if q:
        sql += " AND (title LIKE ? OR author LIKE ?)"
        params.extend(["%" + q + "%", "%" + q + "%"])

    if available:
        sql += " AND status='Available'"

    sql += " ORDER BY id DESC"

    books = conn.execute(sql, params).fetchall()

    total = conn.execute(
        "SELECT COUNT(*) FROM books"
    ).fetchone()[0]

    available_count = conn.execute(
        "SELECT COUNT(*) FROM books WHERE status='Available'"
    ).fetchone()[0]

    issued_count = conn.execute(
        "SELECT COUNT(*) FROM books WHERE status='Issued'"
    ).fetchone()[0]

    conn.close()

    return render_template_string(
        PAGE,
        books=books,
        q=q,
        available=available,
        total=total,
        available_count=available_count,
        issued_count=issued_count
    )

# Add book
@app.route("/add", methods=["POST"])
def add_book():
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    isbn = request.form.get("isbn", "").strip()

    if not title or not author or not isbn:
        flash("Please enter all book details.")
        return redirect(url_for("home"))

    conn = get_db()

    try:
        conn.execute(
            "INSERT INTO books (title, author, isbn) VALUES (?, ?, ?)",
            (title, author, isbn)
        )
        conn.commit()
        flash("Book added successfully!")
    except sqlite3.IntegrityError:
        flash("This ISBN already exists.")

    conn.close()
    return redirect(url_for("home"))


# Issue book
@app.route("/issue/<int:book_id>", methods=["POST"])
def issue_book(book_id):
    conn = get_db()

    result = conn.execute(
        "UPDATE books SET status='Issued' "
        "WHERE id=? AND status='Available'",
        (book_id,)
    )

    conn.commit()

    if result.rowcount > 0:
        flash("Book issued successfully!")
    else:
        flash("Book is not available.")

    conn.close()
    return redirect(url_for("home"))


# Return book
@app.route("/return/<int:book_id>", methods=["POST"])
def return_book(book_id):
    conn = get_db()

    result = conn.execute(
        "UPDATE books SET status='Available' "
        "WHERE id=? AND status='Issued'",
        (book_id,)
    )

    conn.commit()

    if result.rowcount > 0:
        flash("Book returned successfully!")
    else:
        flash("Book is not currently issued.")

    conn.close()
    return redirect(url_for("home"))


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=5000)
