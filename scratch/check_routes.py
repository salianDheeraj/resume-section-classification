from backend.api.app import create_app

app = create_app()
routes = [r.path for r in app.routes if "labeling" in r.path]
print("Labeling routes:", routes)

# Also check all routes
all_routes = [r.path for r in app.routes]
print("Total routes:", len(all_routes))
