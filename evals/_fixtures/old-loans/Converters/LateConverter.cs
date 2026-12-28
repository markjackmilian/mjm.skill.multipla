using System.Globalization;

namespace Lent.Converters;

public class LateConverter : IValueConverter
{
    public static bool IsLate(DateTime lentOn)
    {
        var days = (DateTime.Today - lentOn).Days;
        return days > 21;
    }

    public object? Convert(object? value, Type targetType, object? parameter, CultureInfo culture)
    {
        return Application.Current!.Resources[IsLate((DateTime)value!) ? "Late" : "Primary"];
    }

    public object? ConvertBack(object? value, Type targetType, object? parameter, CultureInfo culture)
        => throw new NotSupportedException();
}
