"""3.5.514: one number, and it is 01032861841 - every transfer path in the product.

Omar, 16 Dec 19:15, verbatim: «هما رقم اصلا 01032861841» and then «هما هماهم بس انا لغبطت في
الارقام» - they are one number and he mixed up the digits when he sent «رقم المحفظه
01023861841» at 08:59. Asked which number the product pages should carry, he answered «خلي علي
الرقم القديم» - the old number, 01032861841. So the 08:59 message was the mistake, not a second
number, and 509's split is wrong in the direction that costs money: the three product pages tell a
customer to transfer to a number that is not his.
"""
import io
import sys

p = sys.argv[1]
s = io.open(p, encoding="utf-8").read()

WRONG = "01023861841"
RIGHT = "01032861841"

# 1. The constant that the transfer line and the payment gate read.
old_num = '_TRANSFER_NUM = "%s"' % WRONG
assert s.count(old_num) == 1, "_TRANSFER_NUM anchor: %d" % s.count(old_num)
s = s.replace(old_num, '_TRANSFER_NUM = "%s"' % RIGHT, 1)

# 2. The line the three product pages print, with the reason it moved written next to it.
old_pay = '_PRODUCT_PAY_DETAILS = "محفظة الموبايل: %s"   # Omar, via Main 09:00. Plain text only:' % WRONG
assert s.count(old_pay) == 1, "_PRODUCT_PAY_DETAILS anchor: %d" % s.count(old_pay)
new_pay = ('# 3.5.514 (Omar 19:15, via Main 19:18): one number, not two. He confirmed 01032861841\n'
           '# is the number and that his 08:59 «رقم المحفظه» message was his own mix-up, and\n'
           '# answered «خلي علي الرقم القديم» when asked which one the product pages should carry.\n'
           '_PRODUCT_PAY_DETAILS = "محفظة الموبايل: %s"   # Plain text only:' % RIGHT)
s = s.replace(old_pay, new_pay, 1)

# 3. Anything else that still says the wrong number.
assert s.count(WRONG) == 2, "expected exactly 2 left before the sweep, found %d" % s.count(WRONG)
s = s.replace(WRONG, RIGHT)

# 4. Prove the sweep, in the file itself.
assert s.count(WRONG) == 0, "the wrong number is still in the file"
assert s.count(RIGHT) >= 11, "expected at least 11 occurrences of the right number, found %d" % s.count(RIGHT)

# 5. Version.
assert s.count('VERSION = "3.5.513"') == 1
s = s.replace('VERSION = "3.5.513"', 'VERSION = "3.5.514"', 1)

io.open(p, "w", encoding="utf-8").write(s)
print("patched", p)
