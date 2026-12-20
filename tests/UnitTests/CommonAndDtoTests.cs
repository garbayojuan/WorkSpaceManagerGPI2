using System.ComponentModel.DataAnnotations;
using WorkSpaceManager.Shared.Common;
using WorkSpaceManager.Shared.DTOs;
using Xunit;

namespace WorkSpaceManager.UnitTests;

public class CommonAndDtoTests
{
    [Fact]
    public void ApiResponse_SuccessResponse_SetsExpectedFields()
    {
        var response = ApiResponse<string>.SuccessResponse("ok");
        Assert.True(response.Success);
        Assert.Equal("ok", response.Data);
        Assert.Equal("Operation completed successfully", response.Message);
        Assert.Empty(response.Errors);
    }

    [Fact]
    public void ApiResponse_ErrorResponse_SingleError_SetsFailure()
    {
        var response = ApiResponse<string>.ErrorResponse("Validation failed", "DeskId is required");
        Assert.False(response.Success);
        Assert.Equal("Validation failed", response.Message);
        Assert.Equal("DeskId is required", Assert.Single(response.Errors));
    }

    [Fact]
    public void PagedResponse_MiddlePage_CalculatesPaginationFlags()
    {
        var page = new PagedResponse<string>(new List<string> { "a", "b" }, 45, 2, 20);
        Assert.Equal(3, page.TotalPages);
        Assert.True(page.HasPreviousPage);
        Assert.True(page.HasNextPage);
    }

    [Fact]
    public void PagedResponse_SinglePage_HasNoAdjacentPages()
    {
        var page = new PagedResponse<string>(new List<string> { "a" }, 1, 1, 20);
        Assert.Equal(1, page.TotalPages);
        Assert.False(page.HasPreviousPage);
        Assert.False(page.HasNextPage);
    }

    [Fact]
    public void CreateBookingRequest_MissingDeskId_FailsValidation()
    {
        var request = new CreateBookingRequest { BookingDate = DateTime.UtcNow.Date.AddDays(1), StartTime = TimeSpan.FromHours(9), EndTime = TimeSpan.FromHours(10) };
        var results = new List<ValidationResult>();
        var isValid = Validator.TryValidateObject(request, new ValidationContext(request), results, validateAllProperties: true);
        Assert.False(isValid);
        Assert.Contains(results, r => r.MemberNames.Contains("DeskId"));
    }

    [Fact]
    public void CreateBookingRequest_ValidPayload_PassesValidation()
    {
        var request = new CreateBookingRequest { DeskId = Guid.NewGuid(), BookingDate = DateTime.UtcNow.Date.AddDays(1), StartTime = TimeSpan.FromHours(9), EndTime = TimeSpan.FromHours(10), Purpose = "Sprint planning" };
        var results = new List<ValidationResult>();
        var isValid = Validator.TryValidateObject(request, new ValidationContext(request), results, validateAllProperties: true);
        Assert.True(isValid);
        Assert.Empty(results);
    }

    [Fact]
    public void BookingSearchRequest_UsesExpectedDefaults()
    {
        var request = new BookingSearchRequest();
        Assert.Equal(1, request.PageNumber);
        Assert.Equal(20, request.PageSize);
    }
}
