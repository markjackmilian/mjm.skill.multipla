using System.Globalization;

namespace Lent.Converters;

public class LateConverter : IValueConverter
{
    public object? Convert(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        var days = (DateTime.Today - (DateTime)value!).Days;
        return Application.Current!.Resources[days > 21 ? "Late" : "Primary"];
    }

    public object? ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture)
        => throw new NotSupportedException();
}
