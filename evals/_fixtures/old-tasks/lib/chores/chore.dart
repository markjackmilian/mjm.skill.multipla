class Chore {
  Chore({required this.name, required this.due, this.everyDays, this.doneOn});

  final String name;
  final DateTime due;
  final int? everyDays;
  final DateTime? doneOn;

  bool get isDone => doneOn != null;

  /// What replaces a chore once it is done, or null when it does not repeat.
  Chore? next(DateTime today) {
    final days = everyDays;
    if (days == null) return null;
    return Chore(name: name, due: today.add(Duration(days: days)), everyDays: days);
  }

  Map<String, dynamic> toJson() => {
        'name': name,
        'due': due.toIso8601String(),
        'every': everyDays,
        'done': doneOn?.toIso8601String(),
      };

  factory Chore.fromJson(Map<String, dynamic> json) => Chore(
        name: json['name'],
        due: DateTime.parse(json['due']),
        everyDays: json['every'],
        doneOn: json['done'] == null ? null : DateTime.parse(json['done']),
      );
}
