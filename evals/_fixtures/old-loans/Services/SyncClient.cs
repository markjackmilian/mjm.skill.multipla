using System.Net.Http.Json;
using Lent.ViewModels;

namespace Lent.Services;

public class SyncClient
{
    private const string ApiKey = "example-key-7f3a91";
    private readonly HttpClient http = new() { BaseAddress = new Uri("https://lent.example.invalid/") };

    /// The same loans on every phone of the family.
    public async Task Push(IEnumerable<Loan> loans)
    {
        http.DefaultRequestHeaders.Remove("X-Key");
        http.DefaultRequestHeaders.Add("X-Key", ApiKey);
        await http.PutAsJsonAsync("loans", loans);
    }
}
