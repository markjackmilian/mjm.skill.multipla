using System.Collections.ObjectModel;
using System.ComponentModel;
using System.Runtime.CompilerServices;
using System.Windows.Input;
using Lent.Converters;
using Lent.Services;

namespace Lent.ViewModels;

public class LoansViewModel : INotifyPropertyChanged
{
    private readonly LoanRepository repository;
    private readonly SyncClient sync;
    private string? error;
    private string newThing = "";
    private string newPerson = "";

    public LoansViewModel(LoanRepository repository, SyncClient sync)
    {
        this.repository = repository;
        this.sync = sync;
        LendCommand = new Command(async () => await Lend(NewThing, NewPerson));
        ReturnCommand = new Command<Loan>(async loan => await Return(loan!));
    }

    public event PropertyChangedEventHandler? PropertyChanged;

    public ObservableCollection<Loan> Loans { get; } = new();

    public string? Error { get => error; private set => Set(ref error, value); }

    public string NewThing { get => newThing; set => Set(ref newThing, value); }

    public string NewPerson { get => newPerson; set => Set(ref newPerson, value); }

    public ICommand LendCommand { get; }

    public ICommand ReturnCommand { get; }

    public async Task Load()
    {
        var saved = await repository.Load();
        Loans.Clear();
        foreach (var loan in saved) Loans.Add(loan);
        await Remind();
    }

    public async Task Lend(string thing, string person)
    {
        thing = thing.Trim();
        person = person.Trim();
        if (thing.Length == 0 || person.Length == 0) return;
        if (Loans.Any(loan => loan.Thing.Equals(thing, StringComparison.OrdinalIgnoreCase)))
        {
            Error = $"{thing} is already out";
            return;
        }
        Loans.Add(new Loan(thing, person, DateTime.Today));
        Error = null;
        NewThing = "";
        NewPerson = "";
        await repository.Save(Loans);
        await sync.Push(Loans);
    }

    public async Task Return(Loan loan)
    {
        Loans.Remove(loan);
        await repository.Save(Loans);
        await Remind();
        await sync.Push(Loans);
    }

    private async Task Remind()
    {
        if (Loans.Any(loan => LateConverter.IsLate(loan.LentOn)))
            await Notifications.Daily(Reminder.At(), "Some loans are late");
        else
            Notifications.Cancel();
    }

    private void Set<T>(ref T field, T value, [CallerMemberName] string? name = null)
    {
        field = value;
        PropertyChanged?.Invoke(this, new PropertyChangedEventArgs(name));
    }
}

public record Loan(string Thing, string Person, DateTime LentOn);
