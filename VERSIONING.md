# Estrategia de ramas y versionado

- **Rama principal:** `master` (trunk-based development con PRs pequeñas).
- **Commits:** Conventional Commits (`feat:`, `fix:`, `chore:`, `build:`, `ci:`, `docs:`).
- **Etiquetas independientes (SemVer por entregable):** `<componente>-vX.Y.Z` (p. ej. `booking-service-v1.0.0`, `web-app-v1.0.0`).
- **Artefactos inmutables:** una única compilación por cambio etiquetada con SHA y versión SemVer, promocionada entre entornos con variables de entorno.
- **Feature flags:** desacoplar despliegue técnico de activación funcional mediante configuración (`appsettings` / variables de entorno) en lugar de ramas largas de release.
