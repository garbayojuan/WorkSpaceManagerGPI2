using System.Text.Json;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using WorkSpaceManager.AuditService.Controllers;
using WorkSpaceManager.AuditService.Data;
using WorkSpaceManager.AuditService.Services;
using Xunit;

namespace WorkSpaceManager.IntegrationTests;

public class AuditServiceIntegrationTests
{
    private static AuditDbContext CreateInMemoryContext()
    {
        var options = new DbContextOptionsBuilder<AuditDbContext>().UseInMemoryDatabase(Guid.NewGuid().ToString()).Options;
        return new AuditDbContext(options);
    }

    [Fact]
    public async Task HealthController_GetHealth_ReturnsOkHealthy()
    {
        await using var context = CreateInMemoryContext();
        await context.Database.EnsureCreatedAsync();
        var controller = new HealthController(context, NullLogger<HealthController>.Instance);
        var ok = Assert.IsType<OkObjectResult>(await controller.GetHealth());
        using var doc = JsonDocument.Parse(JsonSerializer.Serialize(ok.Value));
        Assert.Equal("Healthy", doc.RootElement.GetProperty("Status").GetString());
        Assert.Equal("Connected", doc.RootElement.GetProperty("Database").GetString());
    }

    [Fact]
    public async Task HealthController_GetReadiness_ReturnsOkReady()
    {
        await using var context = CreateInMemoryContext();
        await context.Database.EnsureCreatedAsync();
        var controller = new HealthController(context, NullLogger<HealthController>.Instance);
        var ok = Assert.IsType<OkObjectResult>(await controller.GetReadiness());
        using var doc = JsonDocument.Parse(JsonSerializer.Serialize(ok.Value));
        Assert.Equal("Ready", doc.RootElement.GetProperty("Status").GetString());
    }

    [Fact]
    public void HealthController_GetLiveness_ReturnsOkAlive()
    {
        using var context = CreateInMemoryContext();
        var controller = new HealthController(context, NullLogger<HealthController>.Instance);
        var ok = Assert.IsType<OkObjectResult>(controller.GetLiveness());
        using var doc = JsonDocument.Parse(JsonSerializer.Serialize(ok.Value));
        Assert.Equal("Alive", doc.RootElement.GetProperty("Status").GetString());
    }

    [Fact]
    public async Task AuditLogService_GetAuditLogById_WhenMissing_ReturnsNotFound()
    {
        await using var context = CreateInMemoryContext();
        await context.Database.EnsureCreatedAsync();
        var service = new AuditLogService(context, NullLogger<AuditLogService>.Instance);
        var response = await service.GetAuditLogByIdAsync(Guid.NewGuid(), Guid.NewGuid());
        Assert.False(response.Success);
        Assert.Equal("Audit log not found", response.Message);
        Assert.Null(response.Data);
    }
}
