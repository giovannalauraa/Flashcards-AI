import logging

from fastapi import FastAPI, Depends, status, HTTPException

from sqlalchemy.orm import Session

from app.database.connection import Base, engine, get_db
from app.models.subject import Subject
from app.models.material import Material
from app.models.flashcard import Flashcard
from app.schemas.subject import SubjectCreate, SubjectResponse
from app.schemas.material import MaterialCreate, MaterialResponse, MaterialUpdate
from app.schemas.flashcard import (
    FlashcardCreateRequest,
    FlashcardResponse
)
from app.services.ai.gemini_service import generate_flashcards

logger = logging.getLogger(__name__)

# Cria as tabelas registradas nos modelos
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="MindCards AI API",
    description="API da plataforma inteligente de estudos",
    version="1.0.0"
)

@app.get("/")
def home():
    return {
        "message": "Bem-vindo ao MindCards AI!",
        "status": "online"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "MindCards AI"
    }


@app.get("/database-check")
def database_check():
    try:
        with engine.connect() as connection:
            result = connection.execute(text("SELECT 1"))

            return {
                "database": "connected",
                "test_result": result.scalar()
            }

    except Exception as error:
        return {
            "database": "error",
            "message": str(error)
        }

@app.post(
    "/subjects", # Cria uma nova matéria
    response_model=SubjectResponse,
    status_code=status.HTTP_201_CREATED
)
def create_subject(
    subject: SubjectCreate,
    db: Session = Depends(get_db)
):
    new_subject = Subject(
        name=subject.name,
        description=subject.description
    )

    db.add(new_subject)
    db.commit()
    db.refresh(new_subject)

    return new_subject


@app.get("/subjects", response_model=list[SubjectResponse])
def list_subjects(db: Session = Depends(get_db)):
    subjects = db.query(Subject).all()

    return subjects


@app.post(
    "/subjects/{subject_id}/materials",
    response_model=MaterialResponse,
    status_code=status.HTTP_201_CREATED
)
def create_material(
    subject_id: int,
    material: MaterialCreate,
    db: Session = Depends(get_db)
):
    # Verifica se a matéria existe
    subject = db.query(Subject).filter(
        Subject.id == subject_id
    ).first()

    if not subject:
        raise HTTPException(
            status_code=404,
            detail="Matéria não encontrada."
        )

    new_material = Material(
        subject_id=subject_id,
        title=material.title,
        content=material.content,
        source_type="text"
    )

    db.add(new_material)
    db.commit()
    db.refresh(new_material)

    return new_material


@app.get(
    "/subjects/{subject_id}/materials",
    response_model=list[MaterialResponse]
)
def list_materials(
    subject_id: int,
    db: Session = Depends(get_db)
):
    subject = db.query(Subject).filter(
        Subject.id == subject_id
    ).first()

    if not subject:
        raise HTTPException(
            status_code=404,
            detail="Matéria não encontrada."
        )

    materials = db.query(Material).filter(
        Material.subject_id == subject_id
    ).all()

    return materials


@app.get(
    "/materials/{material_id}",
    response_model=MaterialResponse
)
def get_material(
    material_id: int,
    db: Session = Depends(get_db)
):
    material = db.query(Material).filter(
        Material.id == material_id
    ).first()

    if not material:
        raise HTTPException(
            status_code=404,
            detail="Material não encontrado."
        )

    return material


@app.put(
    "/materials/{material_id}",
    response_model=MaterialResponse
)
def update_material(
    material_id: int,
    material_data: MaterialUpdate,
    db: Session = Depends(get_db)
):
    material = db.query(Material).filter(
        Material.id == material_id
    ).first()

    if not material:
        raise HTTPException(
            status_code=404,
            detail="Material não encontrado."
        )

    update_data = material_data.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="Nenhum dado enviado para atualização."
        )

    if any(value is None for value in update_data.values()):
        raise HTTPException(
            status_code=422,
            detail="Os campos enviados não podem ser nulos."
        )

    for field, value in update_data.items():
        setattr(material, field, value)

    db.commit()
    db.refresh(material)

    return material


@app.delete("/materials/{material_id}")
def delete_material(
    material_id: int,
    db: Session = Depends(get_db)
):
    material = db.query(Material).filter(
        Material.id == material_id
    ).first()

    if not material:
        raise HTTPException(
            status_code=404,
            detail="Material não encontrado."
        )

    db.delete(material)
    db.commit()

    return {
        "message": "Material excluído com sucesso."
    }

@app.post(
    "/materials/{material_id}/generate-flashcards",
    response_model=list[FlashcardResponse],
    status_code=status.HTTP_201_CREATED
)
def create_flashcards(
    material_id: int,
    request: FlashcardCreateRequest,
    db: Session = Depends(get_db)
):
    # Busca o material cadastrado
    material = db.query(Material).filter(
        Material.id == material_id
    ).first()

    if not material:
        raise HTTPException(
            status_code=404,
            detail="Material não encontrado."
        )

    # Solicita a geração dos flashcards ao Gemini
    try:
        result = generate_flashcards(
            content=material.content,
            quantity=request.quantity
        )
    except Exception:
        logger.exception("Erro ao gerar flashcards com Gemini.")
        raise HTTPException(
            status_code=502,
            detail="Não foi possível gerar os flashcards com a IA."
        )

    # Converte o resultado em registros do banco
    new_flashcards = [
        Flashcard(
            material_id=material_id,
            question=item.question,
            answer=item.answer
        )
        for item in result.flashcards
    ]

    # Salva os flashcards no SQLite
    try:
        db.add_all(new_flashcards)
        db.commit()

        for flashcard in new_flashcards:
            db.refresh(flashcard)

    except Exception:
        db.rollback()
        logger.exception("Erro ao salvar flashcards no banco.")
        raise HTTPException(
            status_code=500,
            detail="Não foi possível salvar os flashcards."
        )

    return new_flashcards

@app.get(
    "/materials/{material_id}/flashcards",
    response_model=list[FlashcardResponse]
)
def list_flashcards(
    material_id: int,
    db: Session = Depends(get_db)
):
    material = db.query(Material).filter(
        Material.id == material_id
    ).first()

    if not material:
        raise HTTPException(
            status_code=404,
            detail="Material não encontrado."
        )

    flashcards = db.query(Flashcard).filter(
        Flashcard.material_id == material_id
    ).all()

    return flashcards
