using System.Windows.Input;
using Lent.Services;

namespace Lent.ViewModels;

public class LoansViewModel
{
    private readonly LoanRepository repository;
    private readonly SyncClient sync;

    public LoansViewModel(LoanRepository repository, SyncClient sync)
    {
        this.repository = repository;
        this.sync = sync;
        LendCommand = new Command(async () => await Lend(NewThing, NewPerson));
        ReturnCommand = new Command<Loan>(async loan => await Return(loan!));
    }

    public List<Loan> Loans { get; private set; } = new();

    public string? Error { get; private set; }

    public string NewThing { get; set; } = "";

    public string NewPerson { get; set; } = "";

    public ICommand LendCommand { get; }

    public ICommand ReturnCommand { get; }

    public async Task Load()
    {
        Loans = await repository.Load();
        Notifications.Daily(Reminder.At(), "Some loans are late");
    }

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
