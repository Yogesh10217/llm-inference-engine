# Release Process & Versioning Guidelines

The project follows [Semantic Versioning 2.0.0](https://semver.org/).

---

## Release Pipeline
1. **Pre-Flight Validation**: Run pytest, helm lint, trivy scan.
2. **Tagging**: Create tag `vX.Y.Z`.
3. **CI Build**: GitHub Actions builds container images, publishes to GHCR, and attaches release notes automatically.
