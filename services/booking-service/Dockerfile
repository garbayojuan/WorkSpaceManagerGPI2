FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build
WORKDIR /src
COPY Directory.Packages.props ./
COPY packages/shared/Common/Common.csproj packages/shared/Common/
COPY packages/shared/DTOs/DTOs.csproj packages/shared/DTOs/
COPY packages/shared/Models/Models.csproj packages/shared/Models/
COPY services/booking-service/BookingService.csproj services/booking-service/
RUN dotnet restore services/booking-service/BookingService.csproj
COPY packages/shared/ packages/shared/
COPY services/booking-service/ services/booking-service/
RUN dotnet publish services/booking-service/BookingService.csproj -c Release --no-restore -o /app/publish

FROM mcr.microsoft.com/dotnet/aspnet:8.0 AS runtime
WORKDIR /app
COPY --from=build /app/publish .
EXPOSE 8080
ENTRYPOINT ["dotnet", "WorkSpaceManager.BookingService.dll"]
