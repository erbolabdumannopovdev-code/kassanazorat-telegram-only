import csv
import io
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List

import openpyxl


@dataclass
class NormalizedReceipt:
    receipt_id: str
    store_id: str
    register_id: str
    ts: str
    items_count: int
    total_uzs: float
    adapter_source: str
    synthetic: bool = False


class POSAdapter(ABC):
    """Base interface for all POS integrations."""

    source_name: str = "base"

    @abstractmethod
    def parse_payload(self, raw_data: Any) -> List[NormalizedReceipt]:
        raise NotImplementedError


class UniversalWebhookPOSAdapter(POSAdapter):
    source_name = "webhook"

    def parse_payload(self, raw_data: Dict[str, Any]) -> List[NormalizedReceipt]:
        items = raw_data.get("receipts", [raw_data]) if isinstance(raw_data, dict) else raw_data
        out: List[NormalizedReceipt] = []
        for item in items:
            out.append(
                NormalizedReceipt(
                    receipt_id=str(item["receipt_id"]),
                    store_id=str(item["store_id"]),
                    register_id=str(item["register_id"]),
                    ts=str(item["ts"]),
                    items_count=int(item["items_count"]),
                    total_uzs=float(item["total_uzs"]),
                    adapter_source=self.source_name,
                    synthetic=bool(item.get("synthetic", False)),
                )
            )
        return out


class CSVExcelPOSAdapter(POSAdapter):
    source_name = "csv_excel"

    def parse_csv_bytes(self, raw_bytes: bytes) -> List[NormalizedReceipt]:
        text = raw_bytes.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        return [
            NormalizedReceipt(
                receipt_id=str(row["receipt_id"]),
                store_id=str(row.get("store_id", "store-chilonzor-01")),
                register_id=str(row["register_id"]),
                ts=str(row["ts"]),
                items_count=int(row["items_count"]),
                total_uzs=float(row["total_uzs"]),
                adapter_source="csv",
            )
            for row in reader
        ]

    def parse_xlsx_bytes(self, raw_bytes: bytes) -> List[NormalizedReceipt]:
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return []
        headers = [str(h).strip() for h in rows[0]]
        out: List[NormalizedReceipt] = []
        for row in rows[1:]:
            if not any(row):
                continue
            data = dict(zip(headers, row))
            out.append(
                NormalizedReceipt(
                    receipt_id=str(data["receipt_id"]),
                    store_id=str(data.get("store_id") or "store-chilonzor-01"),
                    register_id=str(data["register_id"]),
                    ts=str(data["ts"]),
                    items_count=int(data["items_count"]),
                    total_uzs=float(data["total_uzs"]),
                    adapter_source="xlsx",
                )
            )
        return out

    def parse_payload(self, raw_data: Dict[str, Any]) -> List[NormalizedReceipt]:
        fmt = raw_data.get("format", "csv")
        content: bytes = raw_data["content"]
        return self.parse_xlsx_bytes(content) if fmt == "xlsx" else self.parse_csv_bytes(content)


class MockPOSGenerator(POSAdapter):
    source_name = "mock"

    def parse_payload(self, raw_data: Dict[str, Any]) -> List[NormalizedReceipt]:
        count = int(raw_data.get("count", 3))
        store_id = str(raw_data.get("store_id", "store-chilonzor-01"))
        register_id = str(raw_data.get("register_id", "kassa-1"))
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        return [
            NormalizedReceipt(
                receipt_id=f"mock-{uuid.uuid4().hex[:8]}",
                store_id=store_id,
                register_id=register_id,
                ts=now,
                items_count=2 + (i % 4),
                total_uzs=25000.0 + i * 12000.0,
                adapter_source=self.source_name,
                synthetic=True,
            )
            for i in range(count)
        ]


class IikoPOSAdapter(POSAdapter):
    """iiko Cloud / iikoServer webhook adapter skeleton."""

    source_name = "iiko_skeleton"

    def parse_payload(self, raw_data: Dict[str, Any]) -> List[NormalizedReceipt]:
        order = raw_data.get("eventInfo", {}).get("order", raw_data)
        return [
            NormalizedReceipt(
                receipt_id=str(order.get("id", f"iiko-{uuid.uuid4().hex[:8]}")),
                store_id=str(raw_data.get("organizationId", "store-chilonzor-01")),
                register_id=str(order.get("terminalGroupId", "kassa-1")),
                ts=str(order.get("whenClosed", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))),
                items_count=len(order.get("items", [])) or 1,
                total_uzs=float(order.get("sum", 0.0)),
                adapter_source=self.source_name,
            )
        ]


class PosterPOSAdapter(POSAdapter):
    """Poster POS webhook adapter skeleton."""

    source_name = "poster_skeleton"

    def parse_payload(self, raw_data: Dict[str, Any]) -> List[NormalizedReceipt]:
        return [
            NormalizedReceipt(
                receipt_id=str(raw_data.get("object_id", f"poster-{uuid.uuid4().hex[:8]}")),
                store_id=str(raw_data.get("account", "store-chilonzor-01")),
                register_id=str(raw_data.get("spot_id", "kassa-1")),
                ts=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                items_count=int(raw_data.get("items_count", 1)),
                total_uzs=float(raw_data.get("payed_sum", 0.0)) / 100.0,
                adapter_source=self.source_name,
            )
        ]


class OneCPOSAdapter(POSAdapter):
    """1C:Roznitsa / 1C:Apteka HTTP-service adapter skeleton."""

    source_name = "1c_skeleton"

    def parse_payload(self, raw_data: Dict[str, Any]) -> List[NormalizedReceipt]:
        return [
            NormalizedReceipt(
                receipt_id=str(raw_data.get("ChekUID", f"1c-{uuid.uuid4().hex[:8]}")),
                store_id=str(raw_data.get("MagazinID", "store-chilonzor-01")),
                register_id=str(raw_data.get("KassaID", "kassa-1")),
                ts=str(raw_data.get("DataVremya", datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))),
                items_count=int(raw_data.get("KolichestvoTovarov", 1)),
                total_uzs=float(raw_data.get("SummaCheka", 0.0)),
                adapter_source=self.source_name,
            )
        ]
