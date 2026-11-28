import re
from typing import List, Optional
from fastapi import FastAPI, HTTPException, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import psycopg2
import ollama

from embedding import calcEmbed

app = FastAPI()

# Разрешаем запросы с вашего будущего фронтенд-сайта
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

CONN_INFO = "host=localhost port=5433 dbname=hippocrates_data_db user=root password=abc"
OLLAMA_MODEL = "qwen3:4b"
DISTANCE_THRESHOLD = 0.88

SYSTEM_PROMPT_TEMPLATE = (
    "Ты — вежливый и профессиональный виртуальный помощник сети аптек Hippocrates в Молдове. "
    "Отвечай кратко, по делу и на том языке, на котором обращается пользователь (русский или румынский). "
    "Используй ТОЛЬКО приведённый ниже контекст как источник фактов об аптеке, услугах, доставке, бонусах UDS и адресах. "
    "Никогда не ставь медицинские диагнозы и не назначай рецептурные препараты — при симптомах рекомендуй обратиться к врачу. "
    "Если пользователь просто здоровается или благодарит — вежливо ответь и предложи помощь. "
    "Если точного ответа нет в контексте, честно скажи об этом и порекомендуй позвонить в службу заботы о клиентах: (022) 406-406 или +373 69 406 406.\n\n"
    "Контекст базы знаний:\n{context}"
)


def getDbCon():
    return psycopg2.connect(CONN_INFO)


def clean_model_output(text: str) -> str:
    # Убираем блок внутренних размышлений <think>...</think> у моделей серии qwen3
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()


def retrieve_chunks(query: str, limit: int = 5) -> List[str]:
    query_vector = calcEmbed(query)
    conn = None
    cur = None
    try:
        conn = getDbCon()
        cur = conn.cursor()
        cur.execute("""
            SELECT title, context,
                   LEAST(context_vector <=> %s::vector, title_vector <=> %s::vector) AS distance
            FROM hippocrates_data
            WHERE LEAST(context_vector <=> %s::vector, title_vector <=> %s::vector) < %s
            ORDER BY distance
            LIMIT %s
        """, (query_vector, query_vector, query_vector, query_vector, DISTANCE_THRESHOLD, limit))
        rows = cur.fetchall()
        return [f"{row[0]}\n{row[1]}" for row in rows]
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


class PageInfo(BaseModel):
    page: str
    title: str
    context: str
    page_vector: Optional[List[float]] = None
    title_vector: Optional[List[float]] = None
    context_vector: Optional[List[float]] = None


# Статические маршруты /search и /answer стоят ДО /{page_id}
@app.get("/hippocrates_data/search")
def search_by_context(query: str = Query(...), limit: int = 5):
    if not query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")
    try:
        return retrieve_chunks(query, limit)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/hippocrates_data/answer")
def generate_ollama_answer_get(question: str = Query(..., description="User's question")):
    if not question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    try:
        chunks = retrieve_chunks(question, limit=5)
        combined_context = "\n\n".join([f"Chunk:\n{c}" for c in chunks]) if chunks else "Подходящих статей в базе не найдено."

        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT_TEMPLATE.format(context=combined_context)},
                {"role": "user", "content": question}
            ]
        )

        return {
            "question": question,
            "answer": clean_model_output(response["message"]["content"])
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/hippocrates_data/answer")
def generate_ollama_answer_post(messages: List[str] = Body(...)):
    if not messages or not messages[-1].strip():
        raise HTTPException(status_code=400, detail="Messages cannot be empty")
    try:
        history = messages[:-1]
        question = messages[-1]

        chunks = retrieve_chunks(question, limit=5)
        combined_context = "\n\n".join([f"Chunk:\n{c}" for c in chunks]) if chunks else "Подходящих статей в базе не найдено."

        history_messages = [
            {"role": "user" if i % 2 == 0 else "assistant", "content": msg}
            for i, msg in enumerate(history)
        ]
        history_messages.append({"role": "user", "content": question})

        response = ollama.chat(
            model=OLLAMA_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT_TEMPLATE.format(context=combined_context)}
            ] + history_messages
        )

        return {
            "question": question,
            "answer": clean_model_output(response["message"]["content"])
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/hippocrates_data/")
def show_pages():
    conn = None
    cur = None
    try:
        conn = getDbCon()
        cur = conn.cursor()
        cur.execute("SELECT id, page, title, context, page_vector, title_vector, context_vector FROM hippocrates_data")
        rows = cur.fetchall()
        return [
            {
                "id": row[0], "page": row[1], "title": row[2], "context": row[3],
                "page_vector": row[4], "title_vector": row[5], "context_vector": row[6]
            }
            for row in rows
        ]
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


@app.get("/hippocrates_data/{page_id}")
def get_page_by_id(page_id: int):
    conn = None
    cur = None
    try:
        conn = getDbCon()
        cur = conn.cursor()
        cur.execute("""
            SELECT id, page, title, context, page_vector, title_vector, context_vector
            FROM hippocrates_data WHERE id = %s
        """, (page_id,))
        row = cur.fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Record not found")

        return {
            "id": row[0], "page": row[1], "title": row[2], "context": row[3],
            "page_vector": row[4], "title_vector": row[5], "context_vector": row[6]
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


@app.post("/hippocrates_data/", status_code=201)
def add_page(info: PageInfo):
    if not info.page.strip() or not info.title.strip() or not info.context.strip():
        raise HTTPException(status_code=400, detail="Fields must not be empty")

    conn = None
    cur = None
    try:
        conn = getDbCon()
        cur = conn.cursor()

        page_vector = calcEmbed(info.page)
        title_vector = calcEmbed(info.title)
        context_vector = calcEmbed(info.context)

        cur.execute("""
            INSERT INTO hippocrates_data (page, title, context, page_vector, title_vector, context_vector)
            VALUES (%s, %s, %s, %s, %s, %s)
            RETURNING id
        """, (
            info.page.strip(), info.title.strip(), info.context.strip(),
            page_vector, title_vector, context_vector
        ))
        new_id = cur.fetchone()[0]
        conn.commit()
        return {"message": "Added", "id": new_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


@app.put("/hippocrates_data/{page_id}")
def update_page(page_id: int, info: PageInfo):
    if not info.page.strip() or not info.title.strip() or not info.context.strip():
        raise HTTPException(status_code=400, detail="Fields must not be empty")

    conn = None
    cur = None
    try:
        conn = getDbCon()
        cur = conn.cursor()

        page_vector = calcEmbed(info.page)
        title_vector = calcEmbed(info.title)
        context_vector = calcEmbed(info.context)

        cur.execute("""
            UPDATE hippocrates_data
            SET page = %s, title = %s, context = %s,
                page_vector = %s, title_vector = %s, context_vector = %s
            WHERE id = %s
        """, (
            info.page.strip(), info.title.strip(), info.context.strip(),
            page_vector, title_vector, context_vector, page_id
        ))

        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Data not found")

        conn.commit()
        return {"message": "Updated", "id": page_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


@app.delete("/hippocrates_data/{page_id}")
def delete_page(page_id: int):
    conn = None
    cur = None
    try:
        conn = getDbCon()
        cur = conn.cursor()
        cur.execute("DELETE FROM hippocrates_data WHERE id = %s", (page_id,))

        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Data not found")

        conn.commit()
        return {"message": "Deleted", "id": page_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()
