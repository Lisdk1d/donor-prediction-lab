from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi import Path as PathParam
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from .model import MODEL_INFO, predict
from .schemas import DonationProfile, ModelInfo, NotFound, Prediction
from .storage import PredictionStore


@asynccontextmanager
async def lifespan(application: FastAPI):
    store = PredictionStore()
    store.initialize()
    application.state.store = store
    yield


app = FastAPI(
    title="Прогноз повторной донации",
    description="Учебный API для расчёта и хранения прогнозов по историческим данным службы крови.",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)
app.mount("/swagger", StaticFiles(directory=Path(__file__).with_name("swagger")), name="swagger")
WEB = Path(__file__).with_name("web")
app.mount("/web", StaticFiles(directory=WEB), name="web")


@app.get("/", response_class=FileResponse, include_in_schema=False)
def web_app() -> FileResponse:
    return FileResponse(WEB / "index.html", media_type="text/html")


@app.get("/docs", response_class=HTMLResponse, include_in_schema=False)
def swagger_ui() -> HTMLResponse:
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title="Прогноз повторной донации — Swagger UI",
        swagger_js_url="/swagger/swagger-ui-bundle.js",
        swagger_css_url="/swagger/swagger-ui.css",
        swagger_favicon_url="data:,",
    )


def get_store(request: Request) -> PredictionStore:
    return request.app.state.store


Store = Annotated[PredictionStore, Depends(get_store)]
PredictionId = Annotated[
    int, PathParam(gt=0, le=2**63 - 1, description="Идентификатор прогноза")
]
NOT_FOUND = {404: {"model": NotFound, "description": "Прогноз с таким идентификатором не найден"}}


def missing_prediction(prediction_id: int) -> HTTPException:
    return HTTPException(status_code=404, detail=f"Прогноз № {prediction_id} не найден")


@app.post("/predictions", status_code=201, summary="Рассчитать и сохранить прогноз")
def create_prediction(
    profile: Annotated[DonationProfile, Body(openapi_examples={
        "first": {
            "summary": "Профиль 2 / 50 / 98",
            "value": {"recency": 2, "frequency": 50, "history": 98},
        },
        "second": {
            "summary": "Профиль 11 / 3 / 23",
            "value": {"recency": 11, "frequency": 3, "history": 23},
        },
        "invalid": {
            "summary": "Ошибка — срок с последней донации больше срока с первой",
            "value": {"recency": 18, "frequency": 4, "history": 12},
        },
    })],
    store: Store,
    response: Response,
) -> Prediction:
    probability, predicted_class = predict(profile)
    saved = store.create(profile, probability, predicted_class)
    response.headers["Location"] = f"/predictions/{saved.id}"
    return saved


@app.get("/predictions", summary="Получить список прогнозов")
def list_predictions(
    store: Store,
    limit: Annotated[int, Query(ge=1, le=100, description="Размер страницы")] = 20,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1, description="Пропустить записей")] = 0,
) -> list[Prediction]:
    """Возвращает прогнозы в порядке убывания идентификатора."""
    return store.list(limit, offset)


@app.get("/predictions/{prediction_id}", summary="Получить прогноз по ID", responses=NOT_FOUND)
def get_prediction(prediction_id: PredictionId, store: Store) -> Prediction:
    prediction = store.get(prediction_id)
    if prediction is None:
        raise missing_prediction(prediction_id)
    return prediction


@app.delete(
    "/predictions/{prediction_id}", status_code=204, response_class=Response,
    summary="Удалить прогноз по ID", responses=NOT_FOUND,
)
def delete_prediction(prediction_id: PredictionId, store: Store) -> Response:
    if not store.delete(prediction_id):
        raise missing_prediction(prediction_id)
    return Response(status_code=204)


@app.get("/model", summary="Получить сведения о модели")
def get_model() -> ModelInfo:
    return MODEL_INFO
