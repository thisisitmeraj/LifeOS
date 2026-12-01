from app.config import DATA_DIR, DATABASE_PATH
from app.services.system import backup_database


def main() -> None:
    if not DATABASE_PATH.exists():
        print("No database exists yet. Backup skipped.")
        return
    filename = backup_database(DATABASE_PATH, DATA_DIR)
    print(f"Backup created: {DATA_DIR / 'backups' / filename}")
    print("Integrity check: ok")


if __name__ == "__main__":
    main()
