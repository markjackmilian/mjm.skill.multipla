namespace Lent;

public static partial class Reminder
{
    /// The reminder comes at nine in the morning, while a loan is late.
    public static partial TimeSpan At() => TimeSpan.FromHours(9);
}
