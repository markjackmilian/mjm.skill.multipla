using Lent.Services;
using Lent.ViewModels;
using Xunit;

namespace Lent.Tests;

public class LoansViewModelTests
{
    [Fact]
    public async Task The_same_thing_cannot_be_lent_twice_whatever_the_case()
    {
        var model = Create();
        await model.Lend("Drill", "Ada");
        await model.Lend("drill ", "Grace");
        Assert.Single(model.Loans);
        Assert.Equal("drill is already out", model.Error);
    }

    [Fact]
    public async Task The_same_person_can_have_many_things()
    {
        var model = Create();
        await model.Lend("Drill", "Ada");
        await model.Lend("Ladder", "Ada");
        Assert.Equal(2, model.Loans.Count);
    }

    private static LoansViewModel Create() => new(new LoanRepository(), new SyncClient());
}
