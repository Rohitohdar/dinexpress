from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import Base, engine
from .routes import auth, restaurants, tables, menu, bookings, payments, admin


def create_app() -> FastAPI:
    app = FastAPI(title="DineXpress API", version="0.1.0")

    # CORS: in dev allow all; can be tightened later
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Include routers
    app.include_router(auth.router)
    app.include_router(restaurants.router)
    app.include_router(tables.router)
    app.include_router(menu.router)
    app.include_router(bookings.router)
    app.include_router(payments.router)
    app.include_router(admin.router)

    return app


app = create_app()


# Create tables on startup
@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)
