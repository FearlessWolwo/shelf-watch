from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.core.templates import templates
from app.db.session import get_db
from app.models.alert import Alert, AlertType
from app.models.product import Product
from app.models.user import User
from app.services.stock import apply_stock_movement

router = APIRouter(prefix="/products", tags=["products"])

SORTABLE_COLUMNS = {
    "name": Product.name,
    "code": Product.code,
    "available_count": Product.available_count,
}


def _parse_non_negative_int(raw: str, field_label: str) -> tuple[int | None, str | None]:
    try:
        value = int(raw)
    except ValueError:
        return None, f"{field_label} must be a whole number."
    if value < 0:
        return None, f"{field_label} must be at least 0."
    return value, None


@router.get("", response_class=HTMLResponse)
def list_products(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    q: str = "",
    critical_low_only: bool = False,
    sort: str = "name",
    order: str = "asc",
) -> HTMLResponse:
    """List all products with search, critical-low filter, and column sorting."""
    query = db.query(Product)

    search_term = q.strip()
    if search_term:
        pattern = f"%{search_term}%"
        query = query.filter(or_(Product.name.ilike(pattern), Product.code.ilike(pattern)))

    if critical_low_only:
        query = query.filter(Product.available_count < Product.critical_low_stock_amount)

    sort_key = sort if sort in SORTABLE_COLUMNS else "name"
    sort_col = SORTABLE_COLUMNS[sort_key]
    sort_dir = "desc" if order == "desc" else "asc"
    query = query.order_by(sort_col.desc() if sort_dir == "desc" else sort_col.asc())

    products = query.all()

    restocked_product_ids = {
        row[0]
        for row in db.query(Alert.product_id)
        .filter(
            Alert.is_active.is_(True),
            Alert.alert_type == AlertType.RECENTLY_RESTOCKED,
        )
        .all()
    }

    return templates.TemplateResponse(
        request,
        "products/list.html",
        {
            "current_user": current_user,
            "products": products,
            "restocked_product_ids": restocked_product_ids,
            "q": q,
            "critical_low_only": critical_low_only,
            "sort": sort_key,
            "order": sort_dir,
        },
    )


@router.get("/new", response_class=HTMLResponse)
def create_product_page(
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
) -> HTMLResponse:
    """Render the create product form."""
    return templates.TemplateResponse(
        request,
        "products/create.html",
        {
            "current_user": current_user,
            "errors": {},
            "form": {
                "name": "",
                "code": "",
                "available_count": "",
                "critical_low_stock_amount": "",
            },
        },
    )


@router.post("/new", response_class=HTMLResponse)
def create_product_submit(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    name: Annotated[str, Form()] = "",
    code: Annotated[str, Form()] = "",
    available_count: Annotated[str, Form()] = "",
    critical_low_stock_amount: Annotated[str, Form()] = "",
) -> Response:
    """Validate and create a new product."""
    name_clean = name.strip()
    code_clean = code.strip()
    errors: dict[str, str] = {}

    if not name_clean:
        errors["name"] = "Product name is required."
    if not code_clean:
        errors["code"] = "Product code is required."
    elif db.query(Product).filter(Product.code == code_clean).first() is not None:
        errors["code"] = "Product code must be unique."

    crit_val, crit_err = _parse_non_negative_int(
        critical_low_stock_amount.strip(),
        "Critical low stock amount",
    )
    if crit_err is not None:
        errors["critical_low_stock_amount"] = crit_err

    avail_val, avail_err = _parse_non_negative_int(
        available_count.strip(),
        "Available count",
    )
    if avail_err is not None:
        errors["available_count"] = avail_err
    elif avail_val is not None and crit_val is not None and avail_val <= crit_val:
        errors["available_count"] = (
            "Available count must be greater than critical low stock amount."
        )

    if errors or avail_val is None or crit_val is None:
        return templates.TemplateResponse(
            request,
            "products/create.html",
            {
                "current_user": current_user,
                "errors": errors,
                "form": {
                    "name": name,
                    "code": code,
                    "available_count": available_count,
                    "critical_low_stock_amount": critical_low_stock_amount,
                },
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    product = Product(
        name=name_clean,
        code=code_clean,
        available_count=avail_val,
        critical_low_stock_amount=crit_val,
        created_by=current_user.id,
    )
    db.add(product)
    db.commit()
    return RedirectResponse(url="/products", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/{product_id}/delete")
def delete_product(
    product_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> RedirectResponse:
    """Delete a product and all related entities."""
    _ = current_user
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    db.delete(product)
    db.commit()
    return RedirectResponse(url="/products", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/{product_id}/stock", response_class=HTMLResponse)
def stock_manager_page(
    product_id: int,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> HTMLResponse:
    """Render the stock manager form for a product."""
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    active_alert = (
        db.query(Alert)
        .filter(Alert.product_id == product.id, Alert.is_active.is_(True))
        .first()
    )
    return templates.TemplateResponse(
        request,
        "products/stock.html",
        {
            "current_user": current_user,
            "product": product,
            "active_alert": active_alert,
            "errors": {},
            "form": {"operation": "add", "amount": ""},
        },
    )


@router.post("/{product_id}/stock", response_class=HTMLResponse)
def stock_manager_submit(
    product_id: int,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    operation: Annotated[str, Form()] = "",
    amount: Annotated[str, Form()] = "",
) -> Response:
    """Validate and apply a stock addition or removal."""
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")

    errors: dict[str, str] = {}
    if operation not in {"add", "remove"}:
        errors["operation"] = "Operation must be add or remove."

    parsed_amount: int | None = None
    try:
        parsed_amount = int(amount.strip())
    except ValueError:
        errors["amount"] = "Amount must be a positive integer."
    else:
        if parsed_amount <= 0:
            errors["amount"] = "Amount must be a positive integer."
        elif operation == "remove" and parsed_amount > product.available_count:
            errors["amount"] = "Cannot remove more than the available count."

    if errors or parsed_amount is None:
        active_alert = (
            db.query(Alert)
            .filter(Alert.product_id == product.id, Alert.is_active.is_(True))
            .first()
        )
        return templates.TemplateResponse(
            request,
            "products/stock.html",
            {
                "current_user": current_user,
                "product": product,
                "active_alert": active_alert,
                "errors": errors,
                "form": {"operation": operation, "amount": amount},
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    apply_stock_movement(
        db=db,
        product=product,
        user_id=current_user.id,
        operation=operation,
        amount=parsed_amount,
    )
    return RedirectResponse(
        url=f"/products/{product.id}/stock",
        status_code=status.HTTP_303_SEE_OTHER,
    )
