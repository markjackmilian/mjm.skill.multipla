using System.Text.Json;
using Lent.ViewModels;

namespace Lent.Services;

public class LoanRepository
{
    private readonly string path = Path.Combine(FileSystem.AppDataDirectory, "lent.json");

    public async Task<List<Loan>> Load()
    {
        if (!File.Exists(path)) return new();
        var loans = JsonSerializer.Deserialize<List<Loan>>(await File.ReadAllTextAsync(path))!;
        return loans.OrderBy(loan => loan.LentOn).ToList();
    }

    public Task Save(IEnumerable<Loan> loans) => File.WriteAllTextAsync(path, JsonSerializer.Serialize(loans));
}
