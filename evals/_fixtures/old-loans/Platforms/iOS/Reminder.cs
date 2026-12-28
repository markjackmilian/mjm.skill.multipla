namespace Lent;

public static partial class Reminder
{
    /// The reminder comes at six in the evening, while a loan is late.
    public static partial TimeSpan At() => TimeSpan.FromHours(18);
}
