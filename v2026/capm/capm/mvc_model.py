

import numpy as np


def position(data):
    return int(np.argmax(data[:,5]))

def current_price(data, position):
    return data[position, 0]



class ativo:
    def __init__ (self, ticker: str, ri: list, rm: list, rf: list, position: int, current_price: float) -> None:
        self.ticker = ticker
        self. ri = ri
        self. rm = rm
        self.rf = rf
        self.position = position
        self.current_price = current_price
    def estimation(self):
        y = np.asarray(self.ri - self.rf, dtype = float)
        x = np.asarray(self.rm - self.rf, dtype = float)
        reg = np.polyfit(y, x, 1)
        return [reg[1], reg[0]] # esta linha inverte a ordem dos coeficientes, pois o np.polyfit fornece primeiro o coef. angular.
    def alfa(self):
        return self.estimation()[0]
    def beta(self):
        return self.estimation()[1]
    def price(self):
        estimated_price = self.current_price*(1 + self.rf[self.position] + self.alfa() + self.beta()*(self.rm[self.position] - self.rf[self.position])  )
        return estimated_price


def risk_return():
    pass

