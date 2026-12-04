"""Application entry point."""

import asyncio
import logging
import os
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, WebSocket
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import directory, fdm, flights, graph, parcel, shadybank, travel
from .api import api, login
from .asterisk import CO_LAN_ROUTES, Gateway
from .balances import ProviderUnavailable, demo_balance
from .link import CONTINUOUS_DATA, VOICE_BETWEEN_SCREENS, lab_call
from .private import PrivateBalances, configure
from .providers import Providers, choose_site, prefix
from .regional import CAPITALS, choose, choose_weather
from .store import DEMO_REVISION, LEGACY_DEMO_REVISION, SERVICES_REVISION, SCREENPHONE_REVISION, TRAVEL_REVISION, Store, StoreError


LOG = logging.getLogger(__name__)


def report_gateway_stop(task):
    if not task.cancelled():
        error = task.exception()
        LOG.error("Gateway task stopped (%s)", type(error).__name__ if error is not None else "unexpected return")


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.sessions = {}
    app.state.simulations = {}
    app.state.failures = deque()
    app.state.db = Store() if os.getenv("ADSI_DB_HOST") else None
    app.state.providers = Providers()
    app.state.shadybank, app.state.shadybank_demo = shadybank.configured(app.state.providers.client, app.state.db)
    private_key = app.state.oidc[2] if app.state.oidc else (
        bytes.fromhex(os.environ["ADSI_DATA_KEY"]) if os.getenv("ADSI_LOCAL_BANK_ENROLLMENT") == "1" else None)
    app.state.private = PrivateBalances(app.state.db, app.state.providers.client, private_key) if (
        private_key and app.state.db) else None
    app.state.local_private = bool(app.state.private and not app.state.oidc and
                                   os.getenv("ADSI_LOCAL_PRIVATE_CALLS") == "1" and
                                   os.getenv("ADSI_SIP_BIND") == "127.0.0.1")

    async def handle_call(route, caller, link, say):
        if route.startswith("co-lan-"):
            mapped = CO_LAN_ROUTES.get(route)
            if os.getenv("ADSI_CO_LAN_ENABLE") != "1" or mapped is None:
                await say("LAN lab service unavailable.")
                return
            if mapped == "shadybank" and not app.state.shadybank_demo:
                await say("ShadyBank is unavailable.")
                return
            route = mapped
        if route == "emu-infoline" and os.getenv("ADSI_EMU_ENABLE") != "1":
            await say("Emulator service unavailable.")
            return
        if route == "lab":
            await lab_call(link, say)
            return
        if route == "balance-demo":
            await demo_balance(link, say, os.getenv("ADSI_DEMO_PIN", ""))
            return
        if route == "shadybank":
            await shadybank.call(app.state.shadybank, app.state.shadybank_demo, link, say)
            return
        if route == "private-balance":
            private = app.state.private
            if private and app.state.oidc and os.getenv("ADSI_PRIVATE_BALANCES") == "1":
                await private.call(caller, link, say)
            else:
                await say("Private balance service unavailable.")
            return
        store = app.state.db
        if route == "private-lab-infoline" and not app.state.local_private:
            await say("Private laboratory calling is unavailable.")
            return
        if route == "resident-lab":
            requested = await store.take_download() if store and os.getenv("ADSI_FDM_ENABLE") == "1" else None
            if not requested or not await fdm.install(link, requested["text"], requested["version"],
                                                      requested.get("launcher", False)):
                await say("No resident download is available.")
            return
        revision = await store.route("infoline" if route in ("private-infoline", "private-lab-infoline", "emu-infoline") else route) if store else None
        if revision is None:
            await say("This application is unavailable.")
            return
        config = (await store.setting("providers"))["value"]
        providers = app.state.providers
        regional = providers.regional if providers.regional_enabled(config) else None
        location = None
        inferred = None
        resolved = False
        assistant_used = False
        document = revision["graph"]
        if revision["id"] == TRAVEL_REVISION and not config.get("assistant"):
            travel_menu = next(node for node in document["nodes"] if node["id"] == "travel")
            travel_menu["choices"] = [choice for choice in travel_menu["choices"] if choice["target"] != "help"]
            travel_menu["prompt"] = "Local travel. Press one for roads, two for ferry status, three for transit, or zero to return."
            document["nodes"] = [node for node in document["nodes"] if node["id"] not in ("help", "help-result")]
        elif revision["id"] in (SERVICES_REVISION, SCREENPHONE_REVISION) and not config.get("assistant"):
            services = next(node for node in document["nodes"] if node["id"] == "services")
            services["choices"] = [choice for choice in services["choices"] if choice["target"] != "help"]
            if revision["id"] == SERVICES_REVISION:
                services["lines"] = ["MORE SERVICES", "1 Flights", "2 Directory 0 Back"]
                services["prompt"] = "More services. Press 1 for flights, 2 for directory, or 0 to return."
            else:
                services["prompt"] = "More services. Press 1 for flights, 2 for directory, 4 for movies, 5 for parcels, or 0 to return."
            document["nodes"] = [node for node in document["nodes"] if node["id"] not in ("help", "help-result")]
        elif revision["id"] in (DEMO_REVISION, LEGACY_DEMO_REVISION) and not config.get("assistant"):
            welcome = document["nodes"][0]
            welcome["choices"] = [choice for choice in welcome["choices"] if choice["digit"] != "5"]
            welcome["lines"][-1] = "0 Exit"
            category = "finance" if revision["id"] == DEMO_REVISION else "stocks"
            welcome["prompt"] = f"CoinLine InfoLine. Press one for news, two for weather, three for {category}, four for lottery, or zero to exit."
            document["nodes"] = [node for node in document["nodes"] if node["id"] not in ("help", "help-result")]

        async def prepare(operation, arguments):
            nonlocal location, inferred, resolved, assistant_used
            if operation.startswith("airport."):
                if arguments.get("airport") == "selected":
                    code = await flights.choose(link, say)
                    return {"airport": code} if code else None
                return arguments
            if operation == "directory.lookup":
                if arguments.get("number") == "selected":
                    number = await directory.choose(link, say, config)
                    return {"number": number} if number else None
                return arguments
            if operation == "parcel.track" and arguments.get("number") == "selected":
                live_parcel = config.get("parcel", False)
                if live_parcel and not providers.parcel.configured():
                    return None
                number = await parcel.collect(link, say, demo=not live_parcel)
                return {"number": number} if number else None
            if operation == "transit.departures" and arguments.get("selection") in ("selected", "route-selected"):
                selection = await providers.transit.prepare(arguments["selection"], link, say, providers.travel_enabled(config, operation))
                return {"selection": selection} if selection else None
            if regional and not resolved:
                resolved = True
                try:
                    async with asyncio.timeout(6):
                        inferred = await regional.location(prefix(caller))
                except TimeoutError:
                    pass
            if operation in travel.ROAD_OPERATIONS or operation in ("weather.alerts", "transit.bulletins"):
                if arguments.get("selection") != "selected":
                    return arguments
                enabled = providers.travel_enabled(config, operation)
                if enabled and not regional:
                    return None
                if operation == "weather.alerts":
                    selection = await providers.travel.prepare_alerts(link, say, inferred, enabled)
                else:
                    kind = travel.ROAD_OPERATIONS.get(operation, "bulletins")
                    selection = await providers.travel.prepare(kind, link, say, inferred, enabled)
                return {"selection": selection} if selection else None
            if operation == "cinema.showtimes" and arguments.get("selection") == "selected":
                enabled = providers.cinema_enabled(config)
                if enabled and not regional:
                    return None
                selection = await providers.cinema.prepare(link, say, inferred, enabled)
                return {"selection": selection} if selection else None
            if operation.startswith("weather.") and arguments.get("site") == "selected":
                if location is None:
                    location = (await choose_weather(link, say, inferred) if regional and not config.get("sites")
                                else await choose_site(config, caller, link, say))
                if not location:
                    return None
                if regional and "|" in location and not inferred:
                    inferred = location.split("|", 1)
                return {"site": location}
            if regional and operation == "market.quote" and arguments.get("instrument") == "selected":
                categories = regional.catalog["stocks"]["categories"]
                category = await choose(link, say, "Stock sectors", [(key, key) for key in categories])
                if category:
                    symbol = await choose(link, say, category, [(symbol, symbol) for symbol in categories[category]])
                    return {"instrument": symbol} if symbol else None
                return None
            if regional and operation == "news.headlines" and arguments.get("topic") == "local" and not inferred:
                province = await choose(link, say, "Choose province", [(key, key) for key in CAPITALS])
                if not province:
                    return None
                inferred = [province, ""]
            if regional and operation == "lottery.draw" and arguments.get("game") == "regional":
                province = inferred[0] if inferred else None
                if not province:
                    province = await choose(link, say, "Choose province", [(key, key) for key in CAPITALS])
                    if province:
                        inferred = [province, ""]
                games = regional.catalog["regional_games"].get(province, [])
                game = await choose(link, say, "Regional draws", [(game, regional.catalog["lottery"][game]["label"]) for game in games])
                return {"game": game} if game else None
            if operation == "assistant.answer":
                if assistant_used:
                    return None
                assistant_used = True
            return arguments

        async def lookup(operation, arguments):
            return await providers.lookup(config, operation, arguments, inferred[0] if inferred else None)

        async def handoff(node):
            if node.get("action") == "balance-demo":
                await demo_balance(link, say, os.getenv("ADSI_DEMO_PIN", ""), connected=True, transactions=True)
                return True
            if node.get("action") == "private-balance":
                private = app.state.private
                if route == "private-lab-infoline" and app.state.local_private:
                    await private.call(caller, link, say, connected=True, expected_subject=private.local_subject())
                elif route == "private-infoline" and private and app.state.oidc and os.getenv("ADSI_PRIVATE_BALANCES") == "1":
                    await private.call(caller, link, say, connected=True)
                else:
                    await link.release()
                    await say("Private balance service unavailable.")
                return True
            return False

        await graph.run_call(document, lookup, link, say, prepare, provider_timeout=20 if regional else 2, handoff=handoff)

    origin = os.getenv("ADSI_ARI_URL")
    task = None
    refresh_task = None
    app.state.gateway = None
    try:
        if app.state.db:
            await app.state.db.pool.open(wait=True, timeout=5)
            if not await app.state.db.ready():
                raise RuntimeError("Database schema is unavailable or incompatible with this application.")
            refresh_task = asyncio.create_task(app.state.providers.refresh(lambda: app.state.db.setting("providers")))
        if origin:
            emu_delay = int(os.getenv("ADSI_EMU_ALERT_DELAY_MS", "1000")) / 1000 if os.getenv("ADSI_EMU_ENABLE") == "1" else 1.0
            emu_profile = (os.getenv("ADSI_EMU_INTERACTION_PROFILE", CONTINUOUS_DATA)
                           if os.getenv("ADSI_EMU_ENABLE") == "1" else CONTINUOUS_DATA)
            app.state.gateway = Gateway(origin, os.environ["ADSI_ARI_PASSWORD"], handle_call, emu_alert_delay=emu_delay,
                                        emu_interaction_profile=emu_profile,
                                        shadybank_profile=os.getenv("ADSI_SHADYBANK_INTERACTION_PROFILE", VOICE_BETWEEN_SCREENS),
                                        co_lan_alert_delay=int(os.getenv("ADSI_CO_LAN_ALERT_DELAY_MS", "1000")) / 1000,
                                        co_lan_profile=os.getenv("ADSI_CO_LAN_INTERACTION_PROFILE", VOICE_BETWEEN_SCREENS))
            task = asyncio.create_task(app.state.gateway.serve())
            task.add_done_callback(report_gateway_stop)
        yield
    finally:
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        if refresh_task:
            refresh_task.cancel()
            await asyncio.gather(refresh_task, return_exceptions=True)
        await app.state.providers.client.aclose()
        app.state.providers.flights.close()
        if app.state.providers.regional:
            await app.state.providers.regional.close()
        if app.state.db:
            await app.state.db.pool.close()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.state.oidc = configure(app)
app.include_router(login)
app.include_router(api)


@app.exception_handler(StoreError)
async def storage_error(request: Request, error: StoreError):
    return JSONResponse({"detail": str(error)}, status_code=error.status)


@app.exception_handler(ProviderUnavailable)
async def provider_error(request: Request, error: ProviderUnavailable):
    return JSONResponse({"detail": str(error)}, status_code=503, headers={"Cache-Control": "no-store"})


@app.get("/health")
async def health(request: Request):
    state = request.app.state
    gateway, database = state.gateway, state.db
    ready = (gateway is None or gateway.connected) and (database is None or await database.ready())
    return JSONResponse({"ready": ready}, status_code=200 if ready else 503)


@app.get("/live")
async def live():
    # Process liveness is independent of the availability of external dependencies.
    return {"alive": True}


@app.websocket("/internal/media")
async def media(socket: WebSocket):
    gateway = app.state.gateway
    if gateway is None:
        await socket.close(code=1008)
        return
    await gateway.accept(socket)


web = Path(__file__).resolve().parents[1] / "web"
if (web / "index.html").is_file():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")
