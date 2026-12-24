"""Unit tests for backend/crud.py using an isolated in-memory SQLite database."""

import unittest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from backend import crud, models, schemas


class TestCrudIsolationAndRollback(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
        models.Base.metadata.create_all(bind=self.engine)
        self.Session = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        self.db = self.Session()

        self.user_a = crud.create_user(
            self.db,
            schemas.UserCreate(
                email="Alice@Example.com",
                name="Alice",
                password="StrongPassword1!",
                company="Alpha Co",
            ),
        )
        self.user_b = crud.create_user(
            self.db,
            schemas.UserCreate(
                email="bob@example.com",
                name="Bob",
                password="StrongPassword2!",
                company="Beta Co",
            ),
        )

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_email_normalization_and_lookup(self):
        self.assertEqual(self.user_a.email, "alice@example.com")
        found = crud.get_user_by_email(self.db, "  ALICE@example.com ")
        self.assertIsNotNone(found)
        self.assertEqual(found.id, self.user_a.id)

    def test_duplicate_email_rolls_back_cleanly(self):
        with self.assertRaises(IntegrityError):
            crud.create_user(
                self.db,
                schemas.UserCreate(
                    email="alice@example.com",
                    name="Duplicate",
                    password="StrongPassword3!",
                ),
            )
        # Session must remain usable after rollback
        self.assertEqual(len(crud.get_business_data(self.db, self.user_a.id)), 0)

    def test_business_data_user_isolation(self):
        rec_a = crud.create_business_data(
            self.db,
            schemas.BusinessDataCreate(data_type="Sales", data={"value": 100, "region": "North"}),
            self.user_a.id,
        )
        self.assertEqual(len(crud.get_business_data(self.db, self.user_a.id)), 1)
        self.assertEqual(len(crud.get_business_data(self.db, self.user_b.id)), 0)
        self.assertFalse(crud.delete_business_data(self.db, rec_a.id, self.user_b.id))
        self.assertTrue(crud.delete_business_data(self.db, rec_a.id, self.user_a.id))

    def test_prediction_and_stats_preserve_negative_r2(self):
        pred = crud.create_prediction(
            self.db,
            schemas.PredictionCreate(
                name="Bad Fit Run",
                model_type="Linear Regression",
                input_data={"values": [{"month": i, "value": i} for i in range(1, 7)]},
            ),
            {"metrics": {"r2_score": -0.45}, "confidence": None},
            self.user_a.id,
        )
        self.assertEqual(pred.status, "completed")
        self.assertAlmostEqual(pred.accuracy_score, -0.45)
        self.assertFalse(crud.delete_prediction(self.db, pred.id, self.user_b.id))

        stats = crud.get_user_stats(self.db, self.user_a.id)
        self.assertEqual(stats["total_predictions"], 1)
        self.assertEqual(stats["completed_predictions"], 1)
        self.assertAlmostEqual(stats["avg_r2_score"], -0.45)
        self.assertIsNone(stats["avg_confidence"])

    def test_integration_toggle_is_user_scoped(self):
        integ = crud.create_integration(
            self.db,
            schemas.IntegrationCreate(service="Slack", config={"source": "marketplace"}),
            self.user_a.id,
        )
        self.assertIsNone(crud.toggle_integration(self.db, integ.id, self.user_b.id))
        toggled = crud.toggle_integration(self.db, integ.id, self.user_a.id)
        self.assertIsNotNone(toggled)
        self.assertFalse(toggled.is_active)

    def test_update_user_and_password_change(self):
        updated = crud.update_user(
            self.db,
            self.user_a.id,
            schemas.UserUpdate(name="Alice Updated", company="Gamma"),
        )
        self.assertEqual(updated.name, "Alice Updated")
        self.assertEqual(updated.company, "Gamma")
        self.assertTrue(crud.change_password(self.db, self.user_a.id, "NewStrongPass9!"))
        self.assertTrue(crud.get_user_by_id(self.db, self.user_a.id).password.startswith("$pbkdf2"))

    def test_delete_all_user_data_only_affects_owner(self):
        crud.create_business_data(
            self.db, schemas.BusinessDataCreate(data_type="Sales", data={"value": 10}), self.user_a.id
        )
        crud.create_business_data(
            self.db, schemas.BusinessDataCreate(data_type="Sales", data={"value": 20}), self.user_b.id
        )
        deleted = crud.delete_all_user_data(self.db, self.user_a.id)
        self.assertEqual(deleted, 1)
        self.assertEqual(len(crud.get_business_data(self.db, self.user_a.id)), 0)
        self.assertEqual(len(crud.get_business_data(self.db, self.user_b.id)), 1)


if __name__ == "__main__":
    unittest.main()
