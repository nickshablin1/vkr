from .auth import router as auth_router
from .tasks import router as tasks_router
from .users import router as users_router
from .lines import router as lines_router
from .replacements import router as replacements_router
from .products import router as products_router
from .dashboard import router as dashboard_router


routers = [auth_router, tasks_router, users_router, lines_router, replacements_router, products_router, dashboard_router]
