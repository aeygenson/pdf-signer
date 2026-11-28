Review, round 4: the round-3 gap is fixed. In tests/test_tester_private_group.py the `grp` and `pwd` imports are now inside the helper and test functions, and the module is skipped with `os.name != "posix"`. The other test file that uses them, tests/test_library_private_group.py, already imported them inside functions. Nothing else changed, and the work still matches the design.
I did not run the tests myself (I have no shell). I read the code only.
Live check by the user (CV and PDF form, typed and scanned signatures, open in Okular/Firefox) is still pending after tester and security.
