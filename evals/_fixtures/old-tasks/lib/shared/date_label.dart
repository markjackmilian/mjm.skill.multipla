const _weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

/// The words under the name of a chore.
String dateLabel(DateTime due, DateTime today) {
  final days = DateTime(due.year, due.month, due.day)
      .difference(DateTime(today.year, today.month, today.day))
      .inDays;
  if (days < 0) return days == -1 ? 'Since yesterday' : 'Late by ${-days} days';
  if (days == 0) return 'Today';
  if (days == 1) return 'Tomorrow';
  if (days < 7) return _weekdays[due.weekday - 1];
  return '${due.day}/${due.month}';
}
