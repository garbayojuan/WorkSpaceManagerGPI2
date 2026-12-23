FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY Directory.Packages.props ./
COPY services/api-gateway/ApiGateway.csproj services/api-gateway/
RUN dotnet restore services/api-gateway/ApiGateway.csproj
COPY services/api-gateway/ services/api-gateway/
RUN dotnet publish services/api-gateway/ApiGateway.csproj -c Release --no-restore -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
EXPOSE 5000
ENTRYPOINT ["dotnet", "WorkSpaceManager.ApiGateway.dll"]
