from __future__ import annotations

from pydantic import BaseModel, Field


class ControllerInfo(BaseModel):
    id: str
    serial_number: str = Field(alias="serialNumber", default="")
    human_name: str = Field(alias="humanName", default="")
    controller_timezone: str = Field(alias="controllerTimezone", default="Europe/Moscow")

    model_config = {"populate_by_name": True}


class SaleItem(BaseModel):
    id: str
    created_at: int = Field(alias="createdAt", default=0)
    total_price: int = Field(alias="totalPrice", default=0)
    income: int = Field(default=0)
    inserted_money: int = Field(alias="insertedMoney", default=0)
    bill: int = Field(default=0)
    coin: int = Field(default=0)
    digital: int = Field(default=0)
    remote_payment: int = Field(alias="remotePayment", default=0)
    remote_deposit: int = Field(alias="remoteDeposit", default=0)
    quantity: int = Field(default=0)
    payment_types: list | dict | None = Field(alias="paymentTypes", default=None)

    model_config = {"populate_by_name": True}


class PaginationInfo(BaseModel):
    current_page: int = Field(alias="currentPage", default=1)
    per_page: int = Field(alias="perPage", default=1000)
    total: int = 0

    model_config = {"populate_by_name": True}
