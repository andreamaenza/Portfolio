library(readr)
totale<-as.vector(NULL)
for(j in 1:7){
vuoto<-as.vector(NULL)
dataminer <- read_csv(paste("C:/Users/Andrea/Desktop/Schedine/Scraping/",j,".csv",sep=""))
r1<-seq(1,nrow(dataminer),19)
r2<-seq(10,nrow(dataminer),19)
tot<-sort(c(r1,r2))
dataminer<-dataminer[tot,]

for(i in seq(1,nrow(dataminer),2)){
  vet1<-strsplit(dataminer$`Column 1`[i],"\\s+")[[1]]
  vet2<-strsplit(dataminer$`Column 1`[i+1],"\\s+")[[1]]
  vet1<-as.numeric(vet1)
  vet2<-as.numeric(vet2)
  riga<-c(vet1,vet2)
  vuoto<-rbind(vuoto,riga)
}

vuoto<-as.data.frame(vuoto)
totale<-rbind(totale,vuoto)
}
vuoto<-totale

library(caret)
nzv <- nearZeroVar(vuoto, saveMetrics = TRUE)
nominzv<-rownames(nzv[which(nzv$zeroVar==T),])
vuoto<-vuoto[ , !(names(vuoto) %in% nominzv)]
vuoto<-vuoto[ , which( !duplicated( t( vuoto ) ) ) ]
#table(duplicated( t( vuoto ) ))
#vuoto<-vuoto[!duplicated(lapply(vuoto, summary))]
nomicolonne<-c("rating_casa","rating_trasf","tiritot_casa","tiritot_trasf","legni_casa","legni_trasf","tiriinp_casa","tiriinp_trasf","tirifuo_casa","tirifuo_trasf","tiriresp_casa","tiriresp_trasf","possesso_casa","possesso_trasf","tocchi_casa","tocchi_trasf","precpas_casa","precpas_trasf","pastot_casa","pastot_trasf","pascompl_casa","pascompl_trasf","paschiave_casa","paschiave_trasf","dribriu_casa","dribriu_trasf","dribtent_casa","dribtent_trasf","succdrib_casa","succdrib_trasf","duaereivin_casa","duaereivin_trasf","duaereiperc_casa","duaereiperc_trasf","duaereiatt_casa","duaereiatt_trasf","duaereidif_casa","duaereidif_trasf","contriu_casa","contriu_trasf","contcomp_casa","contcomp_trasf","succont_casa","succont_trasf","spaz_casa","spaz_trasf","passint_casa","passint_trasf","angoli_casa","angoli_trasf","precangoli_casa","precangoli_trasf","contsub_casa","contsub_trasf","errori_casa","errori_trasf","falli_casa","falli_trasf","fuorigioco_casa","fuorigioc_trasf")
colnames(vuoto)[1:60]<-nomicolonne
#OKKIO: errori (sezione contrasti subiti), contrasti mancati (sezioni contrasti)

#Devo dare un nome alle variabili, contrassegnando quelle dubbie
#merge tra file quote e dati primi tempi
#L'obiettivo è un po' il seguente: vado a valutare quali partite risultano 
#simili dalla clusterizzazione. Vado a riguardarmele e mi chiedo:"Cosa può diversificare
#questi match?"
#Andiamo a rivedere l'analisi delle corrispondenze e quanto fatto in analisi dati
#Optimal grouping
library(readxl)
riprova2 <- read_excel("C:/Users/Andrea/Desktop/Schedine/quote&info.xlsx")
names(riprova2)
riprova2<-riprova2[,-c(1,2,9,10,11:13,17:22,25:28)]
riprova2$HomeTeam...7<-substr(riprova2$HomeTeam...7,1,3)
riprova2$AwayTeam...8<-substr(riprova2$AwayTeam...8,1,3)
colnames(riprova2)[5]<-"HomeTeam"
colnames(riprova2)[6]<-"AwayTeam"

riprova2$Giorno_set<-as.factor(riprova2$Giorno_set)
riprova2$HomeTeam<-as.factor(riprova2$HomeTeam)
riprova2$AwayTeam<-as.factor(riprova2$AwayTeam)
riprova2$HTR<-as.factor(riprova2$HTR)
riprova2$Mese<-as.factor(riprova2$Mese)
evvia<-cbind(riprova2[1:nrow(vuoto),],vuoto)
colnames(evvia)[c(38:41)]<-c("BbMxma2.5","BbAvma2.5","BbMxmi2.5","BbAvmi2.5")


# Descrittive -------------------------------------------------------------

library(tidyverse)
ggplot(data = evvia) +
  geom_point(mapping = aes(x =HTR , y = B365H))

library(car)
Boxplot(B365H~HTR,
        data=evvia,
        main="Different boxplots for each HTR",
        xlab="Risulato primo tempo",
        ylab="Quota squadra casa",
        col="orange",
        border="brown"
)


# Modelli -----------------------------------------------------------------

evvia$cornertot<-evvia$HC+evvia$AC


names(evvia)

evvia<-evvia[,-c(10,11)]

hist(evvia$cornertot)

nzv <- nearZeroVar(evvia, saveMetrics = TRUE)
nominzv<-rownames(nzv[which(nzv$zeroVar==T),])
evvia<-evvia[ , !(names(evvia) %in% nominzv)]

# numeric <- sapply(evvia, function(x) is.numeric(x))
# numeric <-evvia[, numeric]
# correlatedPredictors = findCorrelation(cor(numeric), cutoff = 0.99, names = TRUE)
# correlatedPredictors
#evvia<-evvia[ , !(names(evvia) %in% correlatedPredictors)]

# Attenzione --------------------------------------------------------------

library(factorMerger)
reduce_levels <- mergeFactors(response = evvia$cornertot, factor = evvia$HomeTeam)
#plot(reduce_levels , panel = "GIC",title = "", panelGrid = FALSE )

# save reduced levels
# save reduced levels
opt_grup=cutTree(reduce_levels)
length(opt_grup)
table(opt_grup)

# transform as factor variable  with levels 1,2,...5
opt_grup2=as.numeric(opt_grup)
#table(opt_grup2)

evvia$home=as.factor(opt_grup2)

library(factorMerger)
reduce_levels <- mergeFactors(response = evvia$cornertot, factor = evvia$AwayTeam)
#plot(reduce_levels , panel = "GIC",title = "", panelGrid = FALSE )

# save reduced levels
# save reduced levels
opt_grup=cutTree(reduce_levels)
length(opt_grup)
table(opt_grup)

# transform as factor variable  with levels 1,2,...5
opt_grup2=as.numeric(opt_grup)
#table(opt_grup2)

evvia$away=as.factor(opt_grup2)

score.index <- sample(c(1:dim(evvia)[1]), dim(evvia)[1]*0.3)
diviso <- evvia[-score.index, ]
score <- evvia[score.index, ]
evvia<-diviso


fit<-lm(cornertot ~ ., data=evvia)
#al<-alias(fit)
summary(fit)
#Controllo dipendenze lineari
# ali<-alias(fit)
# bho<-ali$Complete
# bho<-as.data.frame(bho)
# var<-"contsub_casa"
# d<-which(as.numeric(bho[var,])!=0)
# bho[var,d]
perfectlin<-attributes(alias(fit)$Complete)$dimnames[[1]]

evvia<-evvia[ , !(names(evvia) %in% perfectlin)]
score<-score[ , !(names(score) %in% perfectlin)]
names(evvia)


evvia<-evvia[,-c(1:5)]
score<-score[,-c(1:5)]
fit<-lm(cornertot ~ ., data=evvia)
summary(fit)

library(MASS)
selectedMod <- step(fit, direction="both", k =log(nrow(evvia)) )#BIC:log(nrow(evvia)) AIC: 2

selectedMod$call

fit<-lm(formula = cornertot ~ BWA + WHA + BbAvA + tiriinp_casa + angoli_casa + 
          angoli_trasf + precangoli_casa + V111 + V162 + home + precpas_casa, 
        data = evvia)

summary(fit)

par(mfrow=c(2,2)) 
plot(fit)
par(mfrow=c(1,1))

cov=attr(terms(fit), "term.labels") 
cov
b_covar <- evvia[,cov] 

nums <- sapply(b_covar, is.numeric)
b_numeric <- b_covar[,nums] 


y = as.numeric(evvia$cornertot)
X<-b_numeric
X=as.matrix(X)

library(mctest)
imcdiag(X,y)

fit<-lm(formula = cornertot ~ WHA + tiriinp_casa + angoli_casa + 
          angoli_trasf + precangoli_casa  + V162 + home + precpas_casa, 
        data = evvia) #V111

summary(fit)


library(MASS)
boxcoxreg1<-boxcox(fit)
title("Lambda")
lambda=boxcoxreg1$x[which.max(boxcoxreg1$y)]
lambda

library(mgcv)
gam1 = gam(cornertot ~ s(WHA) + s(tiriinp_casa,k=8) + s(angoli_casa) + 
           s(angoli_trasf) + s(precangoli_casa) + s(V162,k=7) + home + s(precpas_casa), 
           data = evvia)

summary(gam1)


anova(fit, gam1, test="LRT")

par(mfrow=c(3,2)) 
plot(gam1)
par(mfrow=c(1,1))

plot(evvia$cornertot,fit$residuals)


tt<-cbind(score$cornertot,predict(fit,score))
tt<-as.data.frame(tt)
tt$nuova<-round(tt$V2,0)
length(which(tt$V1==tt$nuova))/nrow(tt)*100
tt$diff<-abs(tt$V1-tt$nuova)

evvia[which(evvia$cornertot==22),]
plot(fit)

kmeans(vuoto, 3, iter.max = 100, nstart = 100)
