"""
Application Entry Point
"""

import logging
import math
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.domain.exceptions.domain_exceptions import DomainError
from app.infrastructure.market_data import market_data_state
from app.infrastructure.market_data.broadcaster import MarketDataBroadcaster
from app.infrastructure.market_data.finnhub_websocket_client import FinnhubWebSocketClient
from app.presentation.api.v1.auth_router import router as auth_router
from app.presentation.api.v1.economic_calendar_router import router as economic_calendar_router
from app.presentation.api.v1.health_router import router as health_router
from app.presentation.api.v1.market_data_router import router as market_data_router
from app.presentation.api.v1.portfolio_router import router as portfolio_router
from app.presentation.api.v1.quant_router import router as quant_router
from app.presentation.api.v1.risk_router import router as risk_router
from app.presentation.api.v1.backtest_router import router as backtest_router
from app.presentation.api.v1.event_driven_backtest_router import router as event_driven_backtest_router
from app.presentation.api.v1.portfolio_theory_router import router as portfolio_theory_router
from app.presentation.api.v1.kelly_router import router as kelly_router
from app.presentation.api.v1.fama_french_router import router as fama_french_router
from app.presentation.api.v1.watchlist_router import router as watchlist_router
from app.presentation.api.v1.ml_router import router as ml_router
from app.presentation.api.v1.news_router import router as news_router
from app.presentation.api.v1.reports_router import router as reports_router
from app.presentation.api.v1.strategy_router import router as strategy_router
from app.presentation.api.v1.factor_model_router import router as factor_model_router
from app.presentation.api.v1.research_router import router as research_router

settings = get_settings()

# Tanpa ini, logger.info/warning di seluruh app/** (termasuk
# FinnhubWebSocketClient/MarketDataBroadcaster/market_data_router) TIDAK
# PERNAH muncul di `docker compose logs` -- root logger tidak punya
# handler sama sekali secara default, uvicorn hanya mengonfigurasi
# logger "uvicorn"/"uvicorn.access" miliknya sendiri. Level INFO (bukan
# DEBUG) supaya trade tick per-detik (logger.debug di broadcaster) tetap
# tidak membanjiri log produksi.
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Mengelola siklus hidup koneksi Finnhub WebSocket bersama aplikasi.

    Koneksi TIDAK dibuat di sini lagi -- sifatnya lazy, dibuat otomatis
    oleh MarketDataBroadcaster saat client pertama subscribe. Di sini
    kita cukup siapkan instance client dan broadcaster-nya saja.
    """
    client = FinnhubWebSocketClient(settings.FINNHUB_API_KEY, settings.FINNHUB_WS_URL)
    market_data_state.finnhub_ws_client = client
    market_data_state.market_data_broadcaster = MarketDataBroadcaster(client)

    yield

    await client.disconnect_if_idle()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="QuantEdge — Professional Quantitative Trading Platform API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(DomainError)
async def domain_error_fallback_handler(request: Request, exc: DomainError) -> JSONResponse:
    """
    Jaring pengaman untuk DomainError yang tidak ditangkap secara spesifik
    oleh router (masing-masing router tetap menangkap exception yang
    dikenalinya sendiri untuk memetakan ke status code yang lebih tepat --
    handler ini hanya mencegah error tersebut bocor jadi 500 tak terduga).
    """
    return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)})


def _sanitize_non_finite_floats(value):
    """
    Mengganti float NaN/Infinity dengan representasi string aman secara
    rekursif -- dipakai HANYA untuk membangun body response error
    validasi. Beberapa endpoint (mis. Factor Model, CAPM) menerima
    array angka lewat body JSON; Python `json.loads` menerima literal
    NaN/Infinity non-standar, lalu Pydantic menolaknya lewat validator
    (baik built-in maupun custom) -- TAPI FastAPI's default
    RequestValidationError handler ikut menyertakan nilai mentah yang
    ditolak itu di response error (field "input"), dan encoder JSON
    Starlette (allow_nan=False, sesuai standar JSON) akan crash 500
    saat mencoba men-serialize NaN/Infinity tersebut. Sanitasi ini
    memastikan validation error tetap kembali sebagai 422 yang bersih,
    bukan 500 yang tidak terduga -- murni perbaikan penanganan error,
    tidak mengubah hasil valid apa pun.
    """
    if isinstance(value, float) and not math.isfinite(value):
        return "NaN" if value != value else ("Infinity" if value > 0 else "-Infinity")
    if isinstance(value, dict):
        return {k: _sanitize_non_finite_floats(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_sanitize_non_finite_floats(v) for v in value]
    return value


@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """
    Override handler default FastAPI HANYA untuk mencegah crash 500
    saat request body mengandung NaN/Infinity (lihat
    _sanitize_non_finite_floats) -- bentuk response (422 + "detail")
    identik dengan default FastAPI, hanya nilai float non-finite di
    dalamnya yang disanitasi supaya bisa di-serialize.
    """
    sanitized_errors = _sanitize_non_finite_floats(jsonable_encoder(exc.errors()))
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content={"detail": sanitized_errors}
    )


app.include_router(health_router, prefix=settings.API_V1_PREFIX)
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(market_data_router, prefix=settings.API_V1_PREFIX)
app.include_router(portfolio_router, prefix=settings.API_V1_PREFIX)
app.include_router(quant_router, prefix=settings.API_V1_PREFIX)
app.include_router(risk_router, prefix=settings.API_V1_PREFIX)
app.include_router(backtest_router, prefix=settings.API_V1_PREFIX)
app.include_router(event_driven_backtest_router, prefix=settings.API_V1_PREFIX)
app.include_router(portfolio_theory_router, prefix=settings.API_V1_PREFIX)
app.include_router(kelly_router, prefix=settings.API_V1_PREFIX)
app.include_router(fama_french_router, prefix=settings.API_V1_PREFIX)
app.include_router(watchlist_router, prefix=settings.API_V1_PREFIX)
app.include_router(ml_router, prefix=settings.API_V1_PREFIX)
app.include_router(economic_calendar_router, prefix=settings.API_V1_PREFIX)
app.include_router(news_router, prefix=settings.API_V1_PREFIX)
app.include_router(reports_router, prefix=settings.API_V1_PREFIX)
app.include_router(strategy_router, prefix=settings.API_V1_PREFIX)
app.include_router(factor_model_router, prefix=settings.API_V1_PREFIX)
app.include_router(research_router, prefix=settings.API_V1_PREFIX)


@app.get("/")
def root() -> dict[str, str]:
    """Root endpoint sederhana untuk memastikan server hidup."""
    return {"message": "QuantEdge API is running", "docs": "/docs"}
