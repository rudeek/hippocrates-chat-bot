import os
import psycopg2

CONN_INFO = "host=localhost port=5433 dbname=hippocrates_data_db user=root password=abc"


def resetTable():
    conn = psycopg2.connect(CONN_INFO)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("TRUNCATE TABLE hippocrates_data RESTART IDENTITY;")
    cur.close()
    conn.close()
    print("Таблица hippocrates_data очищена.")


def insertInfo(page, title, context):
    conn = None
    cur = None
    try:
        conn = psycopg2.connect(CONN_INFO)
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO hippocrates_data (page, title, context)
            VALUES (%s, %s, %s)
        """, (page, title, context))
        print(f"Добавлен раздел: [{page}] {title}")
    except Exception as e:
        print("Error:", e)
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


def loadFiles(folder="files"):
    resetTable()
    for name in sorted(os.listdir(folder)):
        if not name.endswith(".md"):
            continue
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            text = f.read()

        page = name[:-3]
        for part in text.split("\n#"):
            lines = part.strip().lstrip("#").strip().split("\n", 1)
            if len(lines) < 2:
                continue
            title, context = lines
            if context.strip():
                insertInfo(page, title.strip(), context.strip())


if __name__ == "__main__":
    loadFiles()
