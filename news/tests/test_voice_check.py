"""Tests for voice_check: which words are checked and when a sentence counts as misread."""
import voice_check as vc


def test_hard_words_are_names_after_the_first_word_and_words_with_l_stroke():
    s = "Minister Kosiniak-Kamysz mówi, że głos jest łudząco podobny."
    assert vc.hard_words(s) == ["Kosiniak-Kamysz", "głos", "łudząco"]


def test_misread_name_is_caught():
    s = "Minister Kosiniak-Kamysz mówi, że serwery zostają w Polsce."
    assert vc.missed(s, "Minister Kosiniak-Kamysz mówi, że serwery zostają w Polsce.") == []
    assert vc.missed(s, "Minister Kosiniak-Kamisz mówi, że serwery zostają w Polsce.") == ["Kosiniak-Kamysz"]  # Kamil heard this
    assert vc.missed(s, "Minister Kosiniak mówi, że serwery zostają w Polsce.") == ["Kosiniak-Kamysz"]


def test_dropped_l_stroke_is_caught():
    s = "Znany lektor Jarosław Łukomski pozwał firmę."
    assert "Łukomski" in vc.missed(s, "Znany lektor Jarosław ukomski pozwał firmę.")  # the Ł the model dropped
    assert vc.missed(s, "Znany lektor Jarosław Łukomski pozwał firmę.") == []


def test_digits_in_the_transcript_do_not_count_against_words():
    s = "Dwudziestego siódmego listopada Ministerstwo podpisało umowę."
    assert vc.missed(s, "27 listopada Ministerstwo podpisało umowę.") == []


def test_long_names_tolerate_small_transcription_differences():
    assert vc.missed("Mówi to Zadośćuczynienie.", "Mówi to zadośćuczynieniem.") == []


def test_garbled_common_words_are_caught():
    s = "Uczciwie: to na razie twierdzenie, które sprawdzają niezależni matematycy, i trzeba się upewnić, że sam problem został poprawnie zapisany w kodzie."
    heard = "Uczciwie, jest to dla nas twierdzenie, które sprawdzają niezależnie matematycy i trzeba się upewnić, że sam problem został poprawnie zapisany w kodzie."
    assert "~sentence" in vc.problems(s, heard)
    assert vc.problems(s, s) == []


def test_numbers_as_digits_do_not_fail_the_whole_sentence():
    s = "Rok wcześniej dwadzieścia dwa i siedem dziesiątych procent Polaków."
    assert vc.problems(s, "Rok wcześniej 22,7% Polaków.") == []


def test_abbreviations_whisper_writes_count_as_the_full_words():
    s = "Fable przyda się firmom, na przykład do analizy dokumentów albo programowania."
    assert vc.problems(s, "Fable przyda się firmom, np. do analizy dokumentów albo programowania.") == []


def test_polish_pronunciation_of_a_foreign_name_passes_only_if_listed():
    s = "Narzędzie podpina się pod popularne modele, w tym Claude'a i GPT."
    assert vc.problems(s, "Narzędzie podpina się pod popularne modele, w tym Cloda i GPT.") == []
    assert "Kamysz" in vc.problems("Ranking prowadzi Kamysz.", "Ranking prowadzi Kamisz.")


def test_transcript_cut_short_passes_when_the_clip_is_long_enough():
    s = "Niezależne testy, o których pisał serwis Decrypt, stawiają Astrę na drugim miejscu, za Fable."
    heard = "Niezależne testy, o których pisał serwis Decrypt,"
    assert vc.problems(s, heard, seconds=len(s) / 16, rate=16) == []
    assert "~sentence" in vc.problems(s, heard, seconds=len(heard) / 16, rate=16)  # clip really ends early


def test_garbled_start_is_not_excused_as_cut_short():
    s = "Komisja będzie pilnować przepisów o AI w Polsce i ma prowadzić piaskownice dla firm."
    assert "~sentence" in vc.problems(s, "Komisja jest dla nas", seconds=len(s) / 16, rate=16)


def test_hyphenated_word_heard_as_one_word():
    assert vc.problems("Dla nie-matematyków:", "Dla niematematyków") == []


def test_teen_numbers_and_the_i_between_numbers_are_not_words():
    s = "sto piętnaście i osiem dziesiątych miliarda dolarów przychodu, z czego sto siedem miliardów to centra danych."
    assert vc.problems(s, "115,8 miliarda dolarów przychodu, z czego 107 miliardów to centra danych.") == []


def test_two_words_whisper_glued_together_count_as_said():
    s = "Dron czeka na zgodę amerykańskiego urzędu od łączności i nie trafi do sprzedaży."
    assert vc.problems(s, "Dron czeka na zgodę amerykańskiego urzędu odłączności i nie trafi do sprzedaży.") == []


def test_chatgpt_written_by_whisper_as_two_words():
    assert vc.problems("Oba są w ChatGPT w planach płatnych i w API.", "Oba są w chat GPT w planach płatnych i w API.") == []


def test_speakleash_said_right():
    # 2026-12-11 p3-bielik: whisper writes the right English pronunciation of SpeakLeash as "Spiklish" (no ~sentence: length ok)
    s = "10 listopada Fundacja SpeakLeash i Cyfronet AGH wypuściły nowego Bielika w wersji 3.1."
    assert vc.problems(s, "10 listopada Fundacja Spiklish i Cyfronet AGH wypuściły nowego bielika w wersji 3.1.") == []
