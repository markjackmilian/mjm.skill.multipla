import 'dart:convert';
import 'dart:io';
import 'chore.dart';

class ChoreStore {
  ChoreStore(this.file);

  final File file;

  Future<List<Chore>> load(DateTime today) async {
    if (!await file.exists()) return [];
    try {
      final rows = jsonDecode(await file.readAsString()) as List;
      return rows
          .map((row) => Chore.fromJson(row))
          .where((chore) => !chore.isDone || today.difference(chore.doneOn!).inDays <= 30)
          .toList();
    } on FormatException {
      await file.rename('${file.path}.broken');
      return [];
    }
  }

  Future<void> save(List<Chore> chores) =>
      file.writeAsString(jsonEncode(chores.map((chore) => chore.toJson()).toList()));
}
