from costleak.ingestion.universal_screen import screen
class Frame:
    columns=['p','s','u','q','c','r','a']
    def iter_rows(self):
        return iter([('P',str(i%3),'100' if i<29 else '200',str(10+i%3) if i<29 else '100','USD','R' if i<2 else str(i),'100') for i in range(30)])
def test_independent_screening():
    r=screen(Frame(),dict(product_id='p',supplier_id='s',unit_price='u',quantity='q',currency='c',invoice_id='r',total_amount='a'),{},'')
    assert [x['count'] for x in r]==[1,1,0]
def test_missing_fields():
    assert not any(x['eligible'] for x in screen(Frame(),{}, {},''))
