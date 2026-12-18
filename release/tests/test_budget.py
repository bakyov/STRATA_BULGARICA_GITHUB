import sqlite3
import unittest
import budget

class Budget(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.route={'standard':[dict(input=1,output=5,fixed=1,model='screen')],
                    'advanced':[dict(input=2,output=10,fixed=1,model='review')]}
        self.n=0
    def answer(self,r,p):
        self.n+=1
        return {'usage':{'prompt_tokens':125,'completion_tokens':20},
                'choices':[{'message':{'content':r['model']}}]}
    def call(self,t,m,**kw):
        return budget.dispatch(self.db,t,m,self.route,approved_public=True,send=self.answer,**kw)
    def test_plans(self):
        for p in budget.PLANS:
            with self.db: budget.set_plan(self.db,p)
            self.assertEqual(p,budget.summary(self.db)['plan'])
    def test_dedup(self):
        self.assertEqual('review',self.call('legal','Act')['draft'])
        self.assertEqual('Cached',self.call('legal','Act')['status'])
        self.assertEqual('screen',self.call('extract','Act')['draft'])
        self.assertEqual(2,self.n)
        self.assertEqual(290,budget.summary(self.db)['tokens'])
        self.assertEqual('Rate limited',self.call('extract','New',rpm=2)['status'])
    def test_limit(self):
        self.route['advanced'][0]['fixed']=2000000
        self.assertEqual('Budget reached',self.call('edit','X')['status'])
        self.assertEqual(self.n,0)
    def test_nonpublic(self):
        with self.assertRaises(ValueError): budget.dispatch(self.db,'legal','private',self.route,send=self.answer)
    def test_fallback(self):
        self.route['standard']+=self.route['advanced']
        def fallback(r,p):
            if r['model']=='screen': raise TimeoutError()
            return self.answer(r,p)
        results=budget.batch(self.db,[('extract','A')]*2,self.route,approved_public=True,send=fallback)
        self.assertEqual([{'status':'Recorded','draft':'review'}],results)
        self.assertEqual(1,budget.summary(self.db)['unreconciled'])
