import psycopg2
import ollama

CONN_INFO = "host=localhost port=5433 dbname=hippocrates_data_db user=root password=abc"

def calcEmbed(text, model="nomic-embed-text-v2-moe", max_chars=800):
    text = text.strip()
    if len(text) <= max_chars:
        return ollama.embeddings(model=model, prompt=text)["embedding"]

    # Если текст превышает лимит контекста (512 токенов),
    # делим его на части с нахлёстом и усредняем полученные векторы
    step = 600
    parts = [text[i:i + max_chars] for i in range(0, len(text), step)]
    vecs = [ollama.embeddings(model=model, prompt=part)["embedding"] for part in parts]
    return [sum(values) / len(vecs) for values in zip(*vecs)]


def updateVector():
    try:
        conn = psycopg2.connect(CONN_INFO)
        conn.autocommit = True
        cur = conn.cursor()

        cur.execute("SELECT id, page, title, context FROM hippocrates_data WHERE page_vector IS NULL OR title_vector IS NULL OR context_vector IS NULL")
        rows = cur.fetchall()

        print(f"Updating {len(rows)}")

        for row in rows:
            row_id, page, title, context = row

            page_vec = calcEmbed(page)
            title_vec = calcEmbed(title)
            context_vec = calcEmbed(context)

            cur.execute("UPDATE hippocrates_data SET page_vector = %s, title_vector = %s, context_vector = %s WHERE id = %s", (page_vec, title_vec, context_vec, row_id))

            print("Updated!")

    except Exception as e:
        print("Error:", e)
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

# MAIN
if __name__ == "__main__":
    updateVector()