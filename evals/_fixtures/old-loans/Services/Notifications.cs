using Plugin.LocalNotification;

namespace Lent.Services;

public static class Notifications
{
    private const int Id = 1;

    public static async Task Daily(TimeSpan at, string text)
    {
        var first = DateTime.Today + at;
        if (first < DateTime.Now) first = first.AddDays(1);
        await LocalNotificationCenter.Current.Show(new NotificationRequest
        {
            NotificationId = Id,
            Description = text,
            Schedule = new NotificationRequestSchedule { NotifyTime = first, RepeatType = NotificationRepeat.Daily },
        });
    }

    public static void Cancel() => LocalNotificationCenter.Current.Cancel(Id);
}
