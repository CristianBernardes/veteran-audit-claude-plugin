def shipping_price(weight, state):
    if state == "GO":
        price = weight * 1.37 + 12
    elif state == "SP":
        price = weight * 2.11 + 12
    else:
        price = weight * 3.02 + 12
    return price
