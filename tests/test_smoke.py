import aps_log_analyzer


def test_package_imports():
    assert aps_log_analyzer.__version__


def test_samples_present(sample_day1, sample_day2):
    assert sample_day1.is_file()
    assert sample_day2.is_file()
