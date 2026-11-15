from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session, joinedload, selectinload
from typing import List, Optional
from uuid import UUID

from core.database import get_db
from models.core import Paper, Claim, Annotation, PaperPart, Concept, PaperConcept
from schemas.core import (
    PaperCreate, 
    PaperResponse,
    PaperUpdate,
    ClaimCreate, 
    ClaimResponse,
    ClaimUpdate,
    AnnotationResponse,
    ConceptCreate,
    ConceptResponse,
    ConceptUpdate,
    PaperPartCreate, 
    PaperPartUpdate, 
    PaperPartResponse
)

router = APIRouter(
    prefix="/api/papers",
    tags=["Papers"]
)

SCHOLARLY_ROLES = ("introduces", "applies", "critiques", "extends", "operationalizes")


def _drop_other_kind_outputs(db: Session, paper: Paper, new_kind: str) -> None:
    """Remove the extraction belonging to the *other* kind.

    Switching to literature deletes the AI claims, methods and variables and the
    scholarly concept links; switching back deletes the themes. Claims the user
    wrote by hand (`origin = 'manual'`) are never touched, and the work is put
    back to `pending` so the next enrichment run fills it in with the new profile.
    """
    if new_kind == "literature":
        db.query(Claim).filter(
            Claim.paper_id == paper.paper_id,
            Claim.origin == "ai",
        ).delete(synchronize_session=False)

        db.execute(text("DELETE FROM paper_methods WHERE paper_id = :pid"), {"pid": paper.paper_id})
        db.execute(text("DELETE FROM paper_variables WHERE paper_id = :pid"), {"pid": paper.paper_id})
        db.query(PaperConcept).filter(
            PaperConcept.paper_id == paper.paper_id,
            PaperConcept.role.in_(SCHOLARLY_ROLES),
        ).delete(synchronize_session=False)

        paper.theoretical_framework = None
        paper.discipline = None
        paper.citation_intent = None
    else:
        db.query(PaperConcept).filter(
            PaperConcept.paper_id == paper.paper_id,
            PaperConcept.role == "theme",
        ).delete(synchronize_session=False)

    paper.status = "pending"


def _concept_payload(link: PaperConcept) -> dict:
    concept = link.concept
    return {
        "concept_id":   concept.concept_id,
        "name":         concept.name,
        "definition":   concept.definition,
        "origin":       concept.origin,
        "discipline":   concept.discipline,
        "aliases":      concept.aliases,
        "role":         link.role,
        "context_note": link.context_note,
    }


@router.patch("/{paper_id}", response_model=PaperResponse)
@router.put("/{paper_id}", response_model=PaperResponse)
def update_paper(paper_id: UUID, patch: PaperUpdate, db: Session = Depends(get_db)):
    paper = db.query(Paper).filter(Paper.paper_id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    changes = patch.model_dump(exclude_unset=True)

    new_kind = changes.get("kind")
    if new_kind is not None and new_kind != paper.kind:
        if new_kind not in ("scholarly", "literature"):
            raise HTTPException(status_code=422, detail="kind must be 'scholarly' or 'literature'")
        _drop_other_kind_outputs(db, paper, new_kind)

    for k, v in changes.items():
        setattr(paper, k, v)
    db.commit()
    db.refresh(paper)
    return paper

@router.post("/", response_model=PaperResponse, status_code=201)
def create_paper(paper_in: PaperCreate, db: Session = Depends(get_db)):
    """
    Add a new paper to your database.
    """
    # Optional: check if paper with Zotero key already exists
    if paper_in.zotero_key:
        existing = db.query(Paper).filter(Paper.zotero_key == paper_in.zotero_key).first()
        if existing:
            raise HTTPException(status_code=400, detail="Paper with this Zotero key already exists")

    new_paper = Paper(**paper_in.model_dump())
    db.add(new_paper)
    db.commit()
    db.refresh(new_paper)
    return new_paper

@router.get("/", response_model=List[PaperResponse])
def get_all_papers(db: Session = Depends(get_db)):
    """
    Fetch the entire library of papers.
    """
    # `authors` is eager by default (selectin) and part counts are computed in SQL.
    return db.query(Paper).all()

@router.get("/{paper_id}", response_model=PaperResponse)
def get_paper(paper_id: UUID, db: Session = Depends(get_db)):
    """
    Fetch a specific paper.
    """
    paper = db.query(Paper).filter(Paper.paper_id == paper_id).first()
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    return paper

@router.get("/{paper_id}/claims", response_model=List[ClaimResponse])
def get_claims(paper_id: UUID, db: Session = Depends(get_db)):
    return db.query(Claim).filter(Claim.paper_id == paper_id)\
             .order_by(Claim.created_at.desc()).all()

@router.post("/{paper_id}/claims", response_model=ClaimResponse, status_code=201)
def create_claim(paper_id: UUID, claim_in: ClaimCreate, db: Session = Depends(get_db)):
    # Anything created through the API is the user's own, so it is marked
    # 'manual' and survives a change of the work's kind.
    claim = Claim(
        paper_id=paper_id,
        origin="manual",
        **claim_in.model_dump(exclude={"paper_id"}, exclude_unset=True),
    )
    db.add(claim)
    db.commit()
    db.refresh(claim)
    return claim

@router.patch("/claims/{claim_id}", response_model=ClaimResponse)
def update_claim(claim_id: UUID, patch: ClaimUpdate, db: Session = Depends(get_db)):
    """Edit a claim in place — the review step after enrichment."""
    claim = db.query(Claim).filter(Claim.claim_id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    for k, v in patch.model_dump(exclude_unset=True).items():
        setattr(claim, k, v)
    db.commit()
    db.refresh(claim)
    return claim

@router.delete("/claims/{claim_id}", status_code=204)
def delete_claim(claim_id: UUID, db: Session = Depends(get_db)):
    claim = db.query(Claim).filter(Claim.claim_id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Claim not found")
    db.delete(claim)
    db.commit()


# ── Concepts (scholarly) / Themes (literature) ──────────────────────────────
# One vocabulary, two uses: the link's `role` says which. The dashboard renders
# the same endpoint as a "Themes" tab for literature.

@router.get("/{paper_id}/concepts", response_model=List[ConceptResponse])
def get_concepts(paper_id: UUID, role: Optional[str] = None, db: Session = Depends(get_db)):
    query = (
        db.query(PaperConcept)
        .options(joinedload(PaperConcept.concept))
        .filter(PaperConcept.paper_id == paper_id)
    )
    if role:
        query = query.filter(PaperConcept.role == role)
    return [_concept_payload(link) for link in query.all()]

@router.post("/{paper_id}/concepts", response_model=ConceptResponse, status_code=201)
def create_concept(paper_id: UUID, payload: ConceptCreate, db: Session = Depends(get_db)):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="A concept needs a name")

    # `concepts.name` is unique, so an existing concept is reused rather than
    # duplicated (the enrichment writer follows the same rule).
    concept = db.query(Concept).filter(Concept.name == name).first()
    if concept is None:
        concept = Concept(name=name, definition=payload.definition)
        db.add(concept)
        db.flush()
    elif payload.definition:
        concept.definition = payload.definition

    link = db.query(PaperConcept).filter_by(
        paper_id=paper_id, concept_id=concept.concept_id, role=payload.role
    ).first()

    if link is None:
        link = PaperConcept(
            paper_id=paper_id,
            concept_id=concept.concept_id,
            role=payload.role,
            context_note=payload.context_note,
        )
        db.add(link)
    else:
        link.context_note = payload.context_note

    db.commit()
    db.refresh(link)
    return _concept_payload(link)

@router.patch("/{paper_id}/concepts/{concept_id}", response_model=ConceptResponse)
def update_concept(
    paper_id: UUID,
    concept_id: UUID,
    payload: ConceptUpdate,
    db: Session = Depends(get_db),
):
    link = db.query(PaperConcept).filter_by(paper_id=paper_id, concept_id=concept_id).first()
    if link is None:
        raise HTTPException(status_code=404, detail="Concept not linked to this work")

    changes = payload.model_dump(exclude_unset=True)
    if "context_note" in changes:
        link.context_note = changes["context_note"]

    if changes.get("name"):
        link.concept.name = changes["name"].strip()
    if "definition" in changes:
        link.concept.definition = changes["definition"]

    db.commit()
    db.refresh(link)
    return _concept_payload(link)

@router.delete("/{paper_id}/concepts/{concept_id}", status_code=204)
def delete_concept(paper_id: UUID, concept_id: UUID, db: Session = Depends(get_db)):
    link = db.query(PaperConcept).filter_by(paper_id=paper_id, concept_id=concept_id).first()
    if link is None:
        raise HTTPException(status_code=404, detail="Concept not linked to this work")
    # Only the link is removed: the concept may be shared with other works.
    db.delete(link)
    db.commit()

@router.get("/{paper_id}/annotations", response_model=List[AnnotationResponse])
def get_annotations(paper_id: UUID, db: Session = Depends(get_db)):
    return db.query(Annotation).filter(Annotation.paper_id == paper_id)\
             .order_by(Annotation.page_number).all()

@router.get("/{paper_id}/parts", response_model=List[PaperPartResponse])
def get_parts(paper_id: UUID, db: Session = Depends(get_db)):
    return db.query(PaperPart).filter(PaperPart.paper_id == paper_id)\
             .order_by(PaperPart.position, PaperPart.created_at).all()

@router.post("/{paper_id}/parts", response_model=PaperPartResponse, status_code=201)
def create_part(paper_id: UUID, part_in: PaperPartCreate, db: Session = Depends(get_db)):
    part = PaperPart(paper_id=paper_id, **part_in.model_dump())
    db.add(part)
    db.commit()
    db.refresh(part)
    return part

@router.patch("/parts/{part_id}", response_model=PaperPartResponse)
def update_part(part_id: UUID, patch: PaperPartUpdate, db: Session = Depends(get_db)):
    part = db.query(PaperPart).filter(PaperPart.part_id == part_id).first()
    if not part:
        raise HTTPException(status_code=404, detail="Part not found")
    for k, v in patch.model_dump(exclude_unset=True).items():
        setattr(part, k, v)
    db.commit()
    db.refresh(part)
    return part

@router.delete("/parts/{part_id}", status_code=204)
def delete_part(part_id: UUID, db: Session = Depends(get_db)):
    part = db.query(PaperPart).filter(PaperPart.part_id == part_id).first()
    if not part:
        raise HTTPException(status_code=404, detail="Part not found")
    db.delete(part)
    db.commit()