from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import insert, select


def test_failed_delivery_keeps_alert_visible_and_pending(client, db, add_equipment, monkeypatch):
    from app.models import Alert
    from app.workers import alert_sender

    equipment_id = add_equipment()
    alert_id = db.execute(insert(Alert).values(
        equipment_id=equipment_id, cycle=10, severity="warning", message="Sensor alert",
    ).returning(Alert.id)).scalar_one()
    db.commit()

    class EndPoll(Exception):
        pass

    def stop_after_first_poll(_interval):
        raise EndPoll

    send = AsyncMock(return_value=False)
    monkeypatch.setattr(alert_sender, "send_telegram_alert", send)
    monkeypatch.setattr(alert_sender, "time", SimpleNamespace(sleep=stop_after_first_poll))

    with pytest.raises(EndPoll):
        alert_sender.get_rows_without_alert()

    send.assert_awaited_once()
    assert db.execute(select(Alert.sent_at).where(Alert.id == alert_id)).one().sent_at is None
    response = client.get(f"/alerts/{equipment_id}")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [alert_id]
