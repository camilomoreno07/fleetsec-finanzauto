from pathlib import Path

from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.models import Company, Document, Driver, User, Vehicle
from app.security.passwords import hasher


def seed(engine: Engine, password: str) -> None:
    with Session(engine) as db, db.begin():
        if db.scalar(select(Company.id).limit(1)) is not None:
            return

        for index, name in enumerate(("TransAndes", "LogiPacifico"), start=1):
            company = Company(name=name)
            db.add(company)
            db.flush()
            db.add(Vehicle(company_id=company.id, plate=f"DEM10{index}", model="Volvo FH"))
            roles = ["fleet_manager", "driver", "driver", "driver"]
            if index == 1:
                # The last account has no driver record yet, so one can be created for it.
                roles += ["admin", "driver"]
            for number, role in enumerate(roles, start=1):
                code = f"{index}{number}"
                user = User(
                    company_id=company.id,
                    email=f"user{code}@example.com",
                    full_name=f"Demo {code}",
                    phone="+57 300 000 0000",
                    role=role,
                    password_hash=hasher.hash(password),
                )
                db.add(user)
                if role != "driver" or number == 6:
                    continue
                db.flush()
                driver = Driver(
                    company_id=company.id,
                    user_id=user.id,
                    full_name=user.full_name,
                    national_id=f"DEMO-{code}",
                    license_number=f"LIC-{code}",
                    email=user.email,
                    phone=user.phone,
                )
                db.add(driver)
                db.flush()
                filename = f"driver-{code}.txt"
                db.add(
                    Document(
                        company_id=company.id,
                        driver_id=driver.id,
                        filename=filename,
                        storage_path=filename,
                    )
                )


def seed_documents(directory: Path) -> None:
    # Recreate demo files on restart even when the database is already populated.
    for code in ("12", "13", "14", "22", "23", "24"):
        path = directory / f"driver-{code}.txt"
        path.write_text(f"FleetSec demo document {code}\n", encoding="utf-8")
