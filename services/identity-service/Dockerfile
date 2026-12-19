FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY Directory.Packages.props ./
COPY packages/shared/Common/Common.csproj packages/shared/Common/
COPY packages/shared/DTOs/DTOs.csproj packages/shared/DTOs/
COPY packages/shared/Models/Models.csproj packages/shared/Models/
COPY services/identity-service/IdentityService.csproj services/identity-service/
RUN dotnet restore services/identity-service/IdentityService.csproj
COPY packages/shared/ packages/shared/
COPY services/identity-service/ services/identity-service/
RUN dotnet publish services/identity-service/IdentityService.csproj -c Release --no-restore -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
EXPOSE 8080
ENTRYPOINT ["dotnet", "WorkSpaceManager.IdentityService.dll"]
