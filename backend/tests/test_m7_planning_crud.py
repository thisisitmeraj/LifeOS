from sqlalchemy import select

from app.db.models import (
    Area,
    AuditLog,
    Goal,
    Project,
    Source,
    SourceItem,
    Task,
    TaskSourceLink,
)

BASE = "/api/v1"


def db_for(client):
    from app.db.session import get_db

    return next(client.app.dependency_overrides[get_db]())


def add_area(client, *, active=True):
    db = db_for(client)
    area = Area(name="Synthetic area", type="academic", color="#123456", active=active)
    db.add(area)
    db.commit()
    area_id = area.id
    db.close()
    return area_id


def add_source_link(client, task_id):
    db = db_for(client)
    source = Source(type="pasted", display_name="Synthetic citation source")
    db.add(source)
    db.flush()
    item = SourceItem(
        source_id=source.id,
        content_hash="b" * 64,
        title="Synthetic citation",
        raw_path="files/" + "b" * 64,
        mime="text/plain",
        status="processed",
    )
    db.add(item)
    db.flush()
    link = TaskSourceLink(
        task_id=task_id,
        source_item_id=item.id,
        locator={"kind": "lines", "start": 1, "end": 1},
        evidence_text="Synthetic cited evidence.",
    )
    db.add(link)
    db.commit()
    item_id, link_id = item.id, link.id
    db.close()
    return item_id, link_id


def test_goal_project_task_crud_retirement_and_audit(local_api):
    area_id = add_area(local_api)
    goal = local_api.post(
        f"{BASE}/goals",
        json={
            "title": "Synthetic goal",
            "description": "Initial description",
            "area_id": area_id,
            "target_date": "2027-02-01",
        },
    )
    assert goal.status_code == 201
    goal_id = goal.json()["id"]
    assert local_api.get(f"{BASE}/goals/{goal_id}").json()["target_date"] == "2027-02-01"
    assert goal_id in {row["id"] for row in local_api.get(f"{BASE}/goals").json()}

    goal_update = local_api.patch(
        f"{BASE}/goals/{goal_id}", json={"title": "Updated synthetic goal"}
    )
    assert goal_update.status_code == 200
    assert goal_update.json()["title"] == "Updated synthetic goal"

    project = local_api.post(
        f"{BASE}/projects",
        json={
            "title": "Synthetic project",
            "goal_id": goal_id,
            "area_id": area_id,
            "target_date": "2027-03-01",
        },
    )
    assert project.status_code == 201
    project_id = project.json()["id"]
    assert local_api.get(f"{BASE}/projects/{project_id}").json()["goal_id"] == goal_id
    assert project_id in {row["id"] for row in local_api.get(f"{BASE}/projects").json()}
    updated_project = local_api.patch(
        f"{BASE}/projects/{project_id}", json={"description": "Updated project"}
    )
    assert updated_project.status_code == 200
    assert updated_project.json()["description"] == "Updated project"

    task = local_api.post(
        f"{BASE}/tasks",
        json={
            "title": "Synthetic task",
            "project_id": project_id,
            "goal_id": goal_id,
            "due_at": "2027-03-15",
            "estimate_minutes": 45,
            "estimate_source": "user",
        },
    )
    assert task.status_code == 201
    task_id = task.json()["id"]
    assert task.json()["created_via"] == "manual"
    assert task.json()["due_at"] == "2027-03-15T00:00:00+00:00"
    assert task.json()["source_links"] == []
    assert local_api.get(f"{BASE}/tasks/{task_id}").json()["title"] == "Synthetic task"
    assert task_id in {row["id"] for row in local_api.get(f"{BASE}/tasks").json()}
    task_update = local_api.patch(
        f"{BASE}/tasks/{task_id}", json={"status": "in_progress", "due_confirmed": True}
    )
    assert task_update.status_code == 200
    assert task_update.json()["status"] == "in_progress"
    assert task_update.json()["due_confirmed"] is True

    source_item_id, link_id = add_source_link(local_api, task_id)
    cited = local_api.get(f"{BASE}/tasks/{task_id}").json()["source_links"]
    assert cited == [
        {
            "source_item_id": source_item_id,
            "candidate_id": None,
            "locator": {"kind": "lines", "start": 1, "end": 1},
            "evidence_text": "Synthetic cited evidence.",
        }
    ]

    assert local_api.delete(f"{BASE}/goals/{goal_id}").json()["status"] == "archived"
    assert local_api.delete(f"{BASE}/projects/{project_id}").json()["status"] == "archived"
    assert local_api.delete(f"{BASE}/tasks/{task_id}").json()["status"] == "cancelled"

    db = db_for(local_api)
    assert db.get(Goal, goal_id).status == "archived"
    assert db.get(Project, project_id).status == "archived"
    assert db.get(Task, task_id).status == "cancelled"
    assert db.get(SourceItem, source_item_id) is not None
    assert db.get(TaskSourceLink, link_id) is not None
    for entity, entity_id in (("goal", goal_id), ("project", project_id), ("task", task_id)):
        changes = list(
            db.scalars(
                select(AuditLog)
                .where(AuditLog.entity_type == entity, AuditLog.entity_id == entity_id)
                .order_by(AuditLog.id)
            )
        )
        assert len(changes) >= 3
        assert changes[0].before is None and changes[0].after
        assert changes[-1].before["status"] != changes[-1].after["status"]
        assert all("source_links" not in (entry.after or {}) for entry in changes)
    db.close()


def test_planning_relationship_status_and_date_validation(local_api):
    goal1 = local_api.post(f"{BASE}/goals", json={"title": "Goal one"}).json()
    goal2 = local_api.post(f"{BASE}/goals", json={"title": "Goal two"}).json()
    project = local_api.post(
        f"{BASE}/projects", json={"title": "Project", "goal_id": goal1["id"]}
    ).json()

    assert (
        local_api.post(
            f"{BASE}/goals", json={"title": "Bad status", "status": "unknown"}
        ).status_code
        == 422
    )
    assert (
        local_api.post(
            f"{BASE}/goals", json={"title": "Bad date", "target_date": "not-a-date"}
        ).status_code
        == 422
    )
    missing_goal = local_api.post(
        f"{BASE}/projects", json={"title": "Missing goal", "goal_id": 999999}
    )
    assert missing_goal.status_code == 409, missing_goal.text
    inactive_area = add_area(local_api, active=False)
    assert (
        local_api.post(
            f"{BASE}/goals", json={"title": "Inactive area", "area_id": inactive_area}
        ).status_code
        == 409
    )

    assert (
        local_api.post(
            f"{BASE}/tasks", json={"title": "Missing project", "project_id": 999999}
        ).status_code
        == 409
    )
    assert (
        local_api.post(f"{BASE}/tasks", json={"title": "Bad priority", "priority": 5}).status_code
        == 422
    )
    assert (
        local_api.post(
            f"{BASE}/tasks", json={"title": "Unconfirmed due", "due_confirmed": True}
        ).status_code
        == 422
    )
    assert (
        local_api.post(
            f"{BASE}/tasks",
            json={"title": "Naive timestamp", "due_at": "2027-03-15T12:00:00"},
        ).status_code
        == 422
    )
    assert (
        local_api.post(
            f"{BASE}/tasks",
            json={"title": "Mismatched goal", "project_id": project["id"], "goal_id": goal2["id"]},
        ).status_code
        == 409
    )


def test_task_patch_after_project_archive_records_rejection_without_mutation(local_api):
    project = local_api.post(f"{BASE}/projects", json={"title": "Archived parent"}).json()
    task = local_api.post(
        f"{BASE}/tasks",
        json={"title": "Child task", "project_id": project["id"]},
    ).json()
    archived = local_api.delete(f"{BASE}/projects/{project['id']}")
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"

    response = local_api.patch(f"{BASE}/tasks/{task['id']}", json={"status": "blocked"})
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "blocked"
    assert response.json()["project_id"] == project["id"]

    db = db_for(local_api)
    stored_task = db.get(Task, task["id"])
    assert stored_task.status == "blocked"
    assert stored_task.project_id == project["id"]
    db.close()
