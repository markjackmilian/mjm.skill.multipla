import 'package:flutter_test/flutter_test.dart';
import 'package:chores/chores/chore.dart';

void main() {
  test('a weekly chore done late starts again from the day it was done, not from its due day', () {
    final chore = Chore(name: 'Bins', due: DateTime(2024, 3, 4), everyDays: 7);
    expect(chore.next(DateTime(2024, 3, 6))!.due, DateTime(2024, 3, 13));
  });

  test('a chore done once does not come back', () {
    expect(Chore(name: 'Attic', due: DateTime(2024, 3, 4)).next(DateTime(2024, 3, 4)), isNull);
  });
}
