.PHONY: all clean

all:
	latexmk -pdf -interaction=nonstopmode -halt-on-error main.tex

clean:
	latexmk -c main.tex

.PHONY: publication

publication: main.pdf
	cp main.pdf relationally-preservative-compression.pdf
	latexpand --expand-bbl main.bbl main.tex > relationally-preservative-compression.tex
