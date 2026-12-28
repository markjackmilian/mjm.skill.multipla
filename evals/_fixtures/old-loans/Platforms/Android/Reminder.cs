namespace Lent;

public static partial class Reminder
{
    /// A notification at nine in the morning, for every loan that is late.
    public static partial TimeSpan At() => TimeSpan.FromHours(9);
}
