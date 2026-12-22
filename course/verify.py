"""Offline check of historical and reconstructed source trees. Run from repository root."""
import subprocess
def git(*args):
    return subprocess.check_output(["git",*args],text=True).strip()

print("Upstream historical snapshot:")
print(git("show","-s","--format=%H %ci %s","4e58105bdabcefb22f5590926f991e77fe75ca10"))
cutoff="2024-10-31T23:59:59+08:00"
print("Commits at or before",cutoff,git("rev-list","--count","--until="+cutoff,"4e58105bdabcefb22f5590926f991e77fe75ca10"))
print("Course reconstruction changes versus the later source base:")
print(git("diff","--stat","2facb1fd885b43e842c08024502e67b37e140fce","9e6ede2bbacb159a4060dc27ffd5d14c7b9ea55b"))
