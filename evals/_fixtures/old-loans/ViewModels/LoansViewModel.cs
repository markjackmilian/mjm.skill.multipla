namespace Lent.ViewModels;

public class LoansViewModel
{
    private readonly LoanRepository repository;
    private readonly SyncClient sync;

    public LoansViewModel(LoanRepository repository, SyncClient sync)
    {
        this.repository = repository;
        this.sync = sync;
    }

    public List<Loan> Loans { get; private set; } = new();

    public string? Error { get; private set; }

    public async Task Lend(string thing, string person)
    {
        if (Loans.Any(loan => loan.Thing.Equals(thing.Trim(), StringComparison.OrdinalIgnoreCase)))
        {
            Error = $"{thing.Trim()} is already out";
            return;
        }
        Loans.Add(new Loan(thing.Trim(), person.Trim(), DateTime.Today));
        await repository.Save(Loans);
        await sync.Push(Loans);
    }

    public async Task Return(Loan loan)
    {
        Loans.Remove(loan);
        await repository.Save(Loans);
        await sync.Push(Loans);
    }
}

public record Loan(string Thing, string Person, DateTime LentOn);
