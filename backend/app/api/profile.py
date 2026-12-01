from datetime import date
from typing import Annotated

from fastapi import APIRouter, Path, Query, Response

from app.api.system import Database
from app.db.models import Area, AvailabilityException, AvailabilityRule, Profile
from app.schemas.profile import AreaForm, ExceptionForm, Form, ProfileForm, RuleForm
from app.services import profile

router = APIRouter(prefix="/api/v1")
RowId = Annotated[int, Path(gt=0, le=2**63 - 1)]


@router.get("/profile")
def read_profile(db: Database) -> dict | None:
    return profile.get_profile(db)


@router.put("/profile")
def update_profile(form: ProfileForm, db: Database) -> dict:
    return profile.save_record(db, Profile, form)


@router.get("/availability/free-slots")
def free_slots(db: Database, day: Annotated[date, Query(alias="date")]) -> dict:
    return profile.day_availability(db, day)


def collection(path: str, model: profile.Collection, form: type[Form]) -> APIRouter:
    routes = APIRouter(prefix=path)

    @routes.get("")
    def list_items(db: Database, include_deleted: bool = False) -> list[dict]:
        return profile.list_records(db, model, include_deleted)

    @routes.get("/{row_id}")
    def get_item(row_id: RowId, db: Database) -> dict:
        return profile.serialize(profile.find_record(db, model, row_id))

    @routes.post("", status_code=201)
    def create_item(body: form, db: Database) -> dict:
        return profile.save_record(db, model, body)

    @routes.put("/{row_id}")
    def update_item(row_id: RowId, body: form, db: Database) -> dict:
        return profile.save_record(db, model, body, row_id)

    @routes.delete("/{row_id}", status_code=204)
    def delete_item(row_id: RowId, db: Database) -> Response:
        profile.change_deleted(db, model, row_id, restore=False)
        return Response(status_code=204)

    @routes.post("/{row_id}/restore")
    def restore_item(row_id: RowId, db: Database) -> dict:
        return profile.change_deleted(db, model, row_id, restore=True)

    return routes


router.include_router(collection("/areas", Area, AreaForm))
router.include_router(collection("/availability/rules", AvailabilityRule, RuleForm))
router.include_router(collection("/availability/exceptions", AvailabilityException, ExceptionForm))
