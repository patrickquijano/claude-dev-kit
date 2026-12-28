# Dotnet

## Contents

- Layout · References · Packages · Features · Data · JSON:API · Index

## Layout

Create exactly:

```text
<RepoNamePascalCase>.slnx
global.json
.gitignore
Directory.Build.props
Directory.Packages.props
src/Domain/Domain.csproj
src/Application/Application.csproj
src/Infrastructure/Infrastructure.csproj
src/Presentation/WebApi/Presentation.WebApi.csproj
tests/Domain/Domain.UnitTests.csproj
tests/Application/Application.UnitTests.csproj
tests/Infrastructure/Infrastructure.UnitTests.csproj
tests/Presentation/WebApi/Presentation.WebApi.UnitTests.csproj
tests/IntegrationTests.csproj
```

- Scaffold mode: scaffold in the scratch dir with `new-global`, `new-gitignore`, `new-sln`, `new-proj`, `sln-add`. Steps 6-12 (references, packages, features, ULID, JSON:API, index) all write in the scratch dir; after step 12 run `collisions`, listing each colliding path under `Open:` with the change it would take, and only then `move-files` into the repo root, which never overwrites; print the moved-file list after it. A user file kept by `move-files` is thus never edited by a later step.
- Configure-only: no scratch dir, `collisions`, or `move-files`. Steps 7-12 add only the missing entries in the repo root, and a missing `global.json` is written there too (`new-global`). `.gitignore` is neither written nor required.
- Central Package Management in `Directory.Packages.props`; shared properties (nullable, implicit usings, warnings as errors) in `Directory.Build.props`.
- Accept: every path exists (configure-only: `.gitignore` excepted, and an existing `*.slnx` or `*.sln` stands in for `<RepoNamePascalCase>.slnx`; never add a second solution file); the solution lists all projects.

## References

- Domain → none. Application → Domain. Infrastructure → Application. WebApi → Application and Infrastructure (composition root only). Each unit test project → its target. IntegrationTests → WebApi.
- Accept: `add-ref` edges match this graph and no other.

## Packages

- Per project via `add-pkg`; versions from the resolver, recorded in `Directory.Packages.props`.
- Infrastructure: EF Core and the picked provider, the picked store clients. WebApi: Scalar, `Microsoft.AspNetCore.OpenApi` (development only), Serilog, FluentValidation DI extensions, ULID. Tests: xUnit, mocking, faker, assertions (each license-checked), `Microsoft.AspNetCore.Mvc.Testing`, Testcontainers for each picked store.
- D1: `<Compile Remove>` or `DefaultItemExcludes` in `tests/IntegrationTests.csproj`.
- Accept: `build` passes.

## Features

- Features folders per layer; `Application/Features/<Feature>/Commands/` and `.../Queries/`, with the picked dispatcher or hand-rolled handlers.
- Accept: a sample feature compiles and has a unit test.

## Data

- ULID primary keys through an EF value converter and convention; `created_at` and `updated_at` columns at precision 6, set by a `SaveChanges` interceptor.
- Snake_case names through the cited convention package, or manual mapping (D5).
- Accept: inspection only: the ULID value converter and the precision 6 column configuration are present in the model code.

## JSON:API

- One error format per the API style pick; no ProblemDetails alongside JSON:API `errors` (D3).
- Accept: an unknown route and a validation failure both return the picked error document.

## Index

- `/` is left unmapped; nothing is rendered.
- Accept: a request to `/` returns 404 with no body from a default page.
