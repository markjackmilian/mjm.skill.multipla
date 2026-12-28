using Lent.Services;
using Lent.ViewModels;

namespace Lent.Views;

public partial class LoansPage : ContentPage
{
    private readonly LoansViewModel model = new(new LoanRepository(), new SyncClient());

    public LoansPage()
    {
        InitializeComponent();
        BindingContext = model;
    }

    protected override async void OnAppearing()
    {
        base.OnAppearing();
        await model.Load();
    }
}
