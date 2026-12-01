import hashlib
import math
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import GuidelineEmbedding

CLINICAL_GUIDELINE_CORPUS = [
    {
        "source_title": "ATA Guidelines: Morning Levothyroxine Fasting & Coffee Spacing",
        "category": "DRUG_INTERACTION",
        "chunk_content": (
            "Take Levothyroxine on an empty stomach with a full glass of plain water at least "
            "30 to 60 minutes before breakfast, coffee, espresso, or tea. Caffeine and food "
            "stimulate gastric motility and significantly reduce intestinal absorption."
        ),
    },
    {
        "source_title": "ATA Guidelines: Calcium, Iron & Multivitamin Chelation Buffer",
        "category": "DRUG_INTERACTION",
        "chunk_content": (
            "Separate Levothyroxine by at least 4 hours from calcium carbonate, ferrous sulfate "
            "(iron), magnesium, aluminum-containing antacids, and multivitamins. Multivalent "
            "cations chelate levothyroxine in the gut and block bioavailability."
        ),
    },
    {
        "source_title": "Endocrine Nutrition: Soy, Walnut & High-Fiber Dietary Binding",
        "category": "DIETARY",
        "chunk_content": (
            "Soy protein, soy milk, walnut milk, and high-fiber bran meals can bind thyroid "
            "hormone in the digestive tract. Wait at least 60 to 90 minutes after taking your "
            "morning tablet before consuming soy or high-fiber plant milks."
        ),
    },
    {
        "source_title": "Hashimoto's Nutrition: Cruciferous Vegetables & Goitrogens",
        "category": "DIETARY",
        "chunk_content": (
            "Cruciferous vegetables (broccoli, cabbage, kale, cauliflower) contain goitrogens "
            "that interfere with iodine uptake only when eaten raw in very large quantities. "
            "Steaming or cooking deactivates goitrogenic compounds and makes them safe."
        ),
    },
    {
        "source_title": "Micronutrient Support: Selenium & Zinc in Autoimmune Thyroiditis",
        "category": "CLINICAL_GUIDELINE",
        "chunk_content": (
            "Selenium (found in 1 to 2 Brazil nuts daily) and zinc serve as enzymatic cofactors "
            "for deiodinase enzymes that convert inactive T4 into active T3 hormone. Avoid "
            "excessive iodine kelp supplements, which can exacerbate Hashimoto's flare-ups."
        ),
    },
]


def compute_deterministic_embedding(text: str, dim: int = 1536) -> list[float]:
    vec = [0.0] * dim
    tokens = [t.strip(".,?!:;()[]\"'").lower() for t in text.split() if len(t) > 2]
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] % 2 == 0) else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 6) for v in vec]


async def ensure_guidelines_seeded(db: AsyncSession) -> None:
    count = (await db.execute(select(func.count(GuidelineEmbedding.id)))).scalar_one()
    if count > 0:
        return

    for item in CLINICAL_GUIDELINE_CORPUS:
        emb = compute_deterministic_embedding(f"{item['source_title']} {item['chunk_content']}")
        db.add(
            GuidelineEmbedding(
                source_title=item["source_title"],
                category=item["category"],
                chunk_content=item["chunk_content"],
                embedding=emb,
            )
        )
    await db.commit()


class DietaryQueryRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500)


class DietaryQueryResponse(BaseModel):
    answer: str
    sources: list[str]
    safety_disclaimer: str = (
        "Educational guidance grounded in ATA thyroid guidelines. "
        "Consult your endocrinologist before modifying your Levothyroxine dosage."
    )


async def query_dietary_rag(question: str, db: AsyncSession) -> DietaryQueryResponse:
    await ensure_guidelines_seeded(db)
    q_vec = compute_deterministic_embedding(question)

    stmt = (
        select(GuidelineEmbedding)
        .order_by(GuidelineEmbedding.embedding.cosine_distance(q_vec))
        .limit(2)
    )
    matches = list((await db.execute(stmt)).scalars().all())

    if not matches:
        return DietaryQueryResponse(
            answer="Keep Levothyroxine 60 minutes away from food/coffee and 4 hours from iron or calcium.",
            sources=["ATA Standard Administration Protocol"],
        )

    combined = " ".join(m.chunk_content for m in matches)
    sources = [m.source_title for m in matches]
    return DietaryQueryResponse(answer=combined, sources=sources)
