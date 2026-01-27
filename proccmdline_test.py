import argparse

def proccmdline():
    parser = argparse.ArgumentParser(description = "Liiketunnistin-hahmontunnistin lampunohjain" )
    parser.add_argument("-t", "--testi", help="Testimoodi - ei lampunohjausta", action="store_true")
    args = parser.parse_args()
    return (args)
