namespace Lent;

public static partial class Reminder
{
    /// A notification at six in the evening, for every loan that is late.
    public static partial TimeSpan At() => TimeSpan.FromHours(18);
}
