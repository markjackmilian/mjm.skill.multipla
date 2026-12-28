using Lent.Views;

namespace Lent;

public partial class App : Application
{
    public App()
    {
        InitializeComponent();
        MainPage = new NavigationPage(new LoansPage());
    }
}
