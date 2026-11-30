import json
import os
import unittest
from unittest.mock import patch

from agent.service import answer_question


class AgentContractTests(unittest.TestCase):
    def test_malformed_llm_responses_become_safe_errors(self):
        valid = {'answer':'M220 giá 299 nghìn đồng.', 'product_ids':['SP001'], 'status':'ok'}
        invalid = [[], None, {}, {**valid, 'answer':None}, {**valid, 'answer':123},
                   {**valid, 'answer':''}, {**valid, 'status':'success'},
                   {**valid, 'product_ids':'SP001'}, {**valid, 'product_ids':['SP999']},
                   {**valid, 'product_ids':['SP001', 7]}]
        for payload in invalid:
            with self.subTest(payload=payload), patch.dict(os.environ, {
                'LLM_PROVIDER':'gemini', 'GEMINI_API_KEY':'test-only-key'}, clear=True), patch('openai.OpenAI') as client:
                client.return_value.chat.completions.create.return_value.choices[0].message.content = json.dumps(payload)
                response = answer_question('contract-test', 'M220 giá bao nhiêu?')
                self.assertEqual(response['status'], 'error')
                self.assertEqual(response['product_ids'], [])
                self.assertIsInstance(response['answer'], str)
                self.assertTrue(response['answer'])

    def test_provider_does_not_borrow_another_providers_key(self):
        for provider, key in [('gemini','OPENAI_API_KEY'), ('openai','GEMINI_API_KEY'),
                              ('openai','GROQ_API_KEY'), ('openai','DASHSCOPE_API_KEY'),
                              ('groq','OPENAI_API_KEY'), ('dashscope','GROQ_API_KEY')]:
            with self.subTest(provider=provider), patch.dict(os.environ, {
                'LLM_PROVIDER':provider, key:'other-provider-test-key'}, clear=True), patch('openai.OpenAI') as client:
                self.assertEqual(answer_question('test', 'M220 giá bao nhiêu?')['status'], 'error')
                client.assert_not_called()

    def test_custom_provider_needs_explicit_endpoint(self):
        for provider, key in [('groq','GROQ_API_KEY'), ('dashscope','DASHSCOPE_API_KEY')]:
            with self.subTest(provider=provider), patch.dict(os.environ, {
                'LLM_PROVIDER':provider, key:'provider-test-key'}, clear=True), patch('openai.OpenAI') as client:
                self.assertEqual(answer_question('test', 'M220 giá bao nhiêu?')['status'], 'error')
                client.assert_not_called()


if __name__ == '__main__':
    unittest.main()
