import unittest
from pair import recipient


class PairTest(unittest.TestCase):
    def test_pair(self):
        chat = dict(type='private', id=12345)
        user = dict(username='MyUser', id=12345, is_bot=False)
        msg = {'from': user, 'chat': chat, 'text': '/start temporary'}
        self.assertEqual(recipient({'message': msg}, 'temporary', 'myuser'), '12345')
        for change in ({'text': '/start'}, {'chat': dict(chat, type='group')},
                       {'from': dict(user, is_bot=True)}, {'from': dict(user, id=12567)},
                       {'from': dict(user, username='unknown')}):
            self.assertIsNone(recipient({'message': {**msg, **change}}, 'temporary', 'myuser'))


if __name__ == '__main__':
    unittest.main()
